import json
import pytest
from app import llm
from app.engine import analyze

TEXT = ("REQ-1 The system shall be reliable.\n"
        "REQ-2 The system shall log out idle users after 10 minutes.\n"
        "REQ-3 The system shall keep users logged in at all times.\n")


@pytest.fixture(autouse=True)
def fresh_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(llm, "CACHE_PATH", str(tmp_path / "c.json"))
    monkeypatch.setattr(llm, "_cache", None)


def fake(prompt):
    if "contradict" in prompt:
        return json.dumps({"conflicts": [{"a": "REQ-2", "b": "REQ-3", "reason": "logout vs stay logged in"},
                                         {"a": "REQ-2", "b": "REQ-99", "reason": "invented id"}]})
    items = []
    for line in prompt.split("Requirements:")[1].split("EARS")[0].strip().splitlines():
        rid, text = line.split(": ", 1)
        if "reliable" in text:
            items.append({"id": rid, "testable": False, "problem_words": ["reliable"], "reason": "No measure of reliability.",
                          "rewrite": "The system shall be available [value]% of the time."})
        else:
            items.append({"id": rid, "testable": True, "problem_words": [], "reason": "", "rewrite": "ok"})
    return json.dumps({"items": items})


def test_hybrid_adds_conflicts_rewrites(monkeypatch):
    monkeypatch.setattr(llm, "call_llm", fake)
    res = analyze(TEXT, "hybrid")
    by = {r["id"]: r for r in res["requirements"]}
    assert any(d["type"] == "conflict" for d in by["REQ-2"]["defects"])
    assert any(d["type"] == "conflict" for d in by["REQ-3"]["defects"])
    assert not any("REQ-99" in d["message"] for r in by.values() for d in r["defects"])
    assert by["REQ-1"]["rewrite"].startswith("The system shall be available")
    assert res["notes"] == []


def test_spans_are_real(monkeypatch):
    monkeypatch.setattr(llm, "call_llm", fake)
    for r in analyze(TEXT, "hybrid")["requirements"]:
        for d in r["defects"]:
            assert r["text"][d["span"][0]:d["span"][1]] == d["text"]


def test_fallback_when_no_llm_configured(monkeypatch):
    monkeypatch.delenv("REQLINT_LLM", raising=False)
    hybrid = analyze(TEXT, "hybrid")
    rules = analyze(TEXT, "rules")
    assert hybrid["score"] == rules["score"]
    assert hybrid["notes"] and "unavailable" in hybrid["notes"][0]


def test_fallback_on_garbage_json(monkeypatch):
    monkeypatch.setattr(llm, "call_llm", lambda p: "sorry, I cannot do that")
    res = analyze(TEXT, "hybrid")
    assert res["score"] == analyze(TEXT, "rules")["score"]
    assert res["notes"]


def test_cache_avoids_second_call(monkeypatch):
    calls = []
    def counting(p):
        calls.append(1)
        return fake(p)
    monkeypatch.setattr(llm, "call_llm", counting)
    analyze(TEXT, "hybrid"); n = len(calls)
    analyze(TEXT, "hybrid")
    assert len(calls) == n


def test_batching_uses_few_calls(monkeypatch):
    calls = []
    monkeypatch.setattr(llm, "call_llm", lambda p: (calls.append(1), fake(p))[1])
    analyze(TEXT, "hybrid")
    assert len(calls) == 2  # one batch + one conflict call


def test_retry_on_429(monkeypatch):
    import urllib.error, io
    monkeypatch.setenv("REQLINT_LLM", "openai"); monkeypatch.setenv("REQLINT_LLM_URL", "http://x")
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    n = {"i": 0}
    class R:
        def __enter__(s): return s
        def __exit__(s, *a): pass
        def read(s): return json.dumps({"choices": [{"message": {"content": "{}"}}]}).encode()
    def opener(req, timeout=0):
        n["i"] += 1
        if n["i"] < 3:
            raise urllib.error.HTTPError("http://x", 429, "slow", {}, io.BytesIO(b""))
        return R()
    monkeypatch.setattr(llm.urllib.request, "urlopen", opener)
    assert llm.call_llm("hi") == "{}" and n["i"] == 3


def test_env_file_and_status(tmp_path, monkeypatch):
    for k in ("REQLINT_LLM", "REQLINT_LLM_URL"):
        monkeypatch.setenv(k, "x"); monkeypatch.delenv(k)
    f = tmp_path / ".env"; f.write_text("# c\nREQLINT_LLM=openai\nREQLINT_LLM_URL='http://x'\n")
    llm.load_env(str(f))
    assert llm.status()["configured"] and llm.status()["provider"] == "openai"
