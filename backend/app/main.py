import json
from collections import Counter
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel

from .db import SessionLocal, init_db, Document, Requirement, Defect
from .reader import read_bytes
from .engine import analyze

app = FastAPI(title="ReqLint")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
MAX_BYTES = 5 * 1024 * 1024


@app.on_event("startup")
def _startup():
    init_db()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _doc_or_404(db, doc_id):
    doc = db.get(Document, doc_id)
    if not doc:
        raise HTTPException(404, "Document not found")
    return doc


@app.get("/health")
def health():
    from .llm import status
    return {"ok": True, "ai": status()}


@app.post("/documents")
async def upload(file: UploadFile | None = File(None), text: str | None = Form(None), name: str | None = Form(None),
                 db=Depends(get_db)):
    if file is not None:
        data = await file.read()
        if len(data) > MAX_BYTES:
            raise HTTPException(413, "File is larger than 5 MB.")
        try:
            raw = read_bytes(data, file.filename or "")
        except ValueError as e:
            raise HTTPException(400, str(e))
        except Exception:
            raise HTTPException(400, "Could not read this file. Is it a valid .docx or .pdf?")
        doc_name = file.filename
    elif text and text.strip():
        raw, doc_name = text, name or "Pasted text"
    else:
        raise HTTPException(400, "Send a file or some text.")
    if not raw.strip():
        raise HTTPException(400, "The document is empty.")
    doc = Document(name=doc_name, raw_text=raw)
    db.add(doc)
    db.commit()
    return {"id": doc.id, "name": doc.name}


class AnalyzeBody(BaseModel):
    mode: str = "rules"


@app.post("/documents/{doc_id}/analyze")
def run_analysis(doc_id: int, body: AnalyzeBody | None = None, db=Depends(get_db)):
    doc = _doc_or_404(db, doc_id)
    mode = (body.mode if body else "rules")
    if mode not in ("rules", "hybrid"):
        raise HTTPException(400, "mode must be 'rules' or 'hybrid'")
    result = analyze(doc.raw_text, mode)
    if not result["requirements"]:
        raise HTTPException(422, "No requirements found. Requirements usually contain words like 'shall' or 'must'.")
    doc.requirements.clear()
    db.flush()
    for r in result["requirements"]:
        req = Requirement(label=r["id"], position=r["position"], text=r["text"], score=r["score"],
                          rewrite=r.get("rewrite"))
        for d in r["defects"]:
            req.defects.append(Defect(type=d["type"], characteristic=d["characteristic"], start=d["span"][0],
                                      end=d["span"][1], text=d["text"], message=d["message"],
                                      suggestion=d["suggestion"], source=d["source"]))
        doc.requirements.append(req)
    doc.mode, doc.score = mode, result["score"]
    doc.notes = json.dumps(result.get("notes", []))
    db.commit()
    return {"id": doc.id, "score": doc.score, "notes": result.get("notes", [])}


def _serialize(doc):
    return {
        "id": doc.id, "name": doc.name, "mode": doc.mode, "score": doc.score,
        "uploaded_at": doc.uploaded_at.isoformat() if doc.uploaded_at else None,
        "notes": json.loads(doc.notes or "[]"),
        "requirements": [{
            "id": r.id, "label": r.label, "position": r.position, "text": r.text, "score": r.score, "rewrite": r.rewrite,
            "defects": [{"id": d.id, "type": d.type, "characteristic": d.characteristic, "span": [d.start, d.end],
                         "text": d.text, "message": d.message, "suggestion": d.suggestion,
                         "source": d.source, "status": d.status} for d in r.defects],
        } for r in doc.requirements],
    }


@app.get("/documents/{doc_id}/results")
def results(doc_id: int, db=Depends(get_db)):
    return _serialize(_doc_or_404(db, doc_id))


@app.get("/documents")
def history(db=Depends(get_db)):
    docs = db.query(Document).order_by(Document.uploaded_at.desc()).limit(50).all()
    return [{"id": d.id, "name": d.name, "score": d.score, "mode": d.mode,
             "uploaded_at": d.uploaded_at.isoformat()} for d in docs]


class DefectPatch(BaseModel):
    status: str


@app.patch("/defects/{defect_id}")
def patch_defect(defect_id: int, body: DefectPatch, db=Depends(get_db)):
    if body.status not in ("open", "accepted", "dismissed"):
        raise HTTPException(400, "status must be open, accepted or dismissed")
    d = db.get(Defect, defect_id)
    if not d:
        raise HTTPException(404, "Defect not found")
    d.status = body.status
    db.commit()
    return {"id": d.id, "status": d.status}


@app.get("/stats")
def stats(db=Depends(get_db)):
    """Numbers for the dashboard: score per document over time and defect counts by type."""
    docs = db.query(Document).filter(Document.score.isnot(None)).order_by(Document.uploaded_at).limit(50).all()
    counts = Counter()
    for d in db.query(Defect).filter(Defect.status != "dismissed").all():
        counts[d.type] += 1
    return {
        "documents": [{"id": d.id, "name": d.name, "score": d.score, "uploaded_at": d.uploaded_at.isoformat()} for d in docs],
        "defects_by_type": dict(counts),
        "total_documents": len(docs),
        "total_defects": sum(counts.values()),
    }


@app.get("/documents/{doc_id}/report.pdf")
def report(doc_id: int, db=Depends(get_db)):
    from .report import build_pdf
    doc = _doc_or_404(db, doc_id)
    if doc.score is None:
        raise HTTPException(409, "Analyse the document first.")
    pdf = build_pdf(_serialize(doc))
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in doc.name.rsplit(".", 1)[0])[:40] or "report"
    return Response(pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="reqlint_{safe}.pdf"'})
