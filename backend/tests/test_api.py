import io, os, tempfile
os.environ["REQLINT_DB"] = f"sqlite:///{tempfile.mkdtemp()}/t.db"
import docx
from fastapi.testclient import TestClient
from app.main import app

SAMPLE = "REQ-1 The system shall be user-friendly.\nREQ-2 The system shall support 500 users within 2 seconds.\n"


def client():
    return TestClient(app)


def test_full_flow_text():
    with client() as c:
        r = c.post("/documents", data={"text": SAMPLE, "name": "demo"})
        assert r.status_code == 200
        did = r.json()["id"]
        a = c.post(f"/documents/{did}/analyze", json={"mode": "rules"})
        assert a.status_code == 200
        res = c.get(f"/documents/{did}/results").json()
        assert len(res["requirements"]) == 2
        d = res["requirements"][0]["defects"][0]
        assert d["type"] == "vague_term"
        p = c.patch(f"/defects/{d['id']}", json={"status": "dismissed"})
        assert p.json()["status"] == "dismissed"
        assert any(x["id"] == did for x in c.get("/documents").json())


def test_reanalyze_does_not_duplicate():
    with client() as c:
        did = c.post("/documents", data={"text": SAMPLE}).json()["id"]
        c.post(f"/documents/{did}/analyze", json={})
        c.post(f"/documents/{did}/analyze", json={})
        assert len(c.get(f"/documents/{did}/results").json()["requirements"]) == 2


def test_docx_upload():
    d = docx.Document()
    d.add_paragraph("REQ-1 The system should be fast.")
    buf = io.BytesIO(); d.save(buf)
    with client() as c:
        r = c.post("/documents", files={"file": ("a.docx", buf.getvalue())})
        assert r.status_code == 200
        assert c.post(f"/documents/{r.json()['id']}/analyze", json={}).status_code == 200


def test_errors():
    with client() as c:
        assert c.post("/documents", data={}).status_code == 400
        assert c.post("/documents", files={"file": ("a.exe", b"x")}).status_code == 400
        assert c.post("/documents", files={"file": ("a.docx", b"notdocx")}).status_code == 400
        assert c.get("/documents/9999/results").status_code == 404
        did = c.post("/documents", data={"text": "Just some prose with nothing to see here at all."}).json()["id"]
        assert c.post(f"/documents/{did}/analyze", json={}).status_code == 422
        assert c.post(f"/documents/{did}/analyze", json={"mode": "x"}).status_code == 400


def test_report_stats_and_notes():
    with client() as c:
        did = c.post("/documents", data={"text": SAMPLE + "REQ-3 The system shall be reliable <b>&</b> fast.\n"}).json()["id"]
        assert c.get(f"/documents/{did}/report.pdf").status_code == 409
        a = c.post(f"/documents/{did}/analyze", json={"mode": "hybrid"}).json()
        assert a["notes"]  # no LLM configured -> note explaining the fallback
        res = c.get(f"/documents/{did}/results").json()
        assert res["notes"] == a["notes"]
        r = c.get(f"/documents/{did}/report.pdf")
        assert r.status_code == 200 and r.content[:5] == b"%PDF-"
        s = c.get("/stats").json()
        assert s["total_documents"] >= 1 and s["total_defects"] > 0


def _post(c, name, data):
    return c.post("/documents", files={"file": (name, data)})


def test_corrupt_and_empty_files_give_clear_errors():
    with client() as c:
        for name, data in [("a.docx", b"not a zip"), ("a.pdf", b"%PDF-broken"), ("a.txt", b"   \n"), ("a.exe", b"MZ")]:
            r = _post(c, name, data)
            assert r.status_code == 400, name
            assert isinstance(r.json()["detail"], str) and r.json()["detail"]


def test_encodings():
    with client() as c:
        text = "REQ-1 The system shall store café names.\n"
        for enc in ("utf-8-sig", "utf-16", "cp1252"):
            r = _post(c, "a.txt", text.encode(enc))
            assert r.status_code == 200, enc


def test_docx_table_only():
    d = docx.Document()
    t = d.add_table(rows=2, cols=2)
    t.cell(0, 0).text, t.cell(0, 1).text = "REQ-1", "The system shall be fast."
    t.cell(1, 0).text, t.cell(1, 1).text = "REQ-2", "The system shall log out idle users after 10 minutes."
    buf = io.BytesIO(); d.save(buf)
    with client() as c:
        did = _post(c, "t.docx", buf.getvalue()).json()["id"]
        c.post(f"/documents/{did}/analyze", json={"mode": "rules"})
        assert len(c.get(f"/documents/{did}/results").json()["requirements"]) == 2


def test_large_document_is_fast():
    import time
    text = "\n".join(f"REQ-{i} The system shall respond to request type {i} within 2 seconds." for i in range(1500))
    t = time.time()
    from app.engine import analyze
    res = analyze(text, "rules")
    assert len(res["requirements"]) == 1500 and time.time() - t < 30


def test_too_big_upload_rejected():
    with client() as c:
        assert _post(c, "a.txt", b"x" * (5 * 1024 * 1024 + 10)).status_code in (400, 413)


def test_old_database_is_upgraded(tmp_path, monkeypatch):
    import sqlite3
    from sqlalchemy import create_engine
    from app import db
    f = tmp_path / "old.db"
    con = sqlite3.connect(f)
    con.execute("CREATE TABLE documents (id INTEGER PRIMARY KEY, name VARCHAR NOT NULL, raw_text TEXT NOT NULL, uploaded_at DATETIME, mode VARCHAR, score INTEGER)")
    con.commit(); con.close()
    monkeypatch.setattr(db, "engine", create_engine(f"sqlite:///{f}"))
    db.init_db()
    cols = [r[1] for r in sqlite3.connect(f).execute("PRAGMA table_info(documents)")]
    assert "notes" in cols
