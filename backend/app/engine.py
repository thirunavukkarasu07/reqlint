"""The single hand-off function: analyze(text, mode)."""
from .splitter import split_requirements
from .rules import run_rules
from .scoring import requirement_score, document_score


def analyze(text: str, mode: str = "rules") -> dict:
    """mode: 'rules' (offline) or 'hybrid' (rules + LLM; LLM layer added later, falls back to rules)."""
    reqs = split_requirements(text)
    out = []
    for r in reqs:
        defects = run_rules(r["text"])
        for d in defects:
            d["requirement_id"] = r["id"]
        out.append({**r, "defects": defects, "score": requirement_score(defects)})
    notes: list[str] = []
    if mode == "hybrid":
        from .llm import llm_checks
        try:
            out = llm_checks(out, notes)
        except Exception as e:  # last-resort safety net: hybrid must never be worse than rules
            notes.append(f"AI layer failed, showing rule results only ({e})")
    return {"mode": mode, "score": document_score([r["score"] for r in out]), "requirements": out, "notes": notes}
