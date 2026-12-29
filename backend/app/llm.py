"""LLM layer. One function talks to the model (call_llm); everything else is validation and fallback.

Configure with environment variables:
  REQLINT_LLM      = openai | ollama | none   (default: none -> hybrid falls back to rules only)
  REQLINT_LLM_URL  = base URL. openai: any OpenAI-compatible endpoint (Gemini, Groq, OpenRouter...)
                     ollama default: http://localhost:11434
  REQLINT_LLM_KEY  = API key (openai style only)
  REQLINT_LLM_MODEL= model name
"""
import hashlib, json, os, re, time, urllib.error, urllib.request
from pathlib import Path

from .scoring import requirement_score, document_score

BATCH_SIZE = 5
RETRIES = 3


def load_env(path: str | None = None) -> None:
    """Read KEY=VALUE lines from backend/.env (or the given file) without overriding real env vars."""
    f = Path(path) if path else Path(__file__).resolve().parent.parent / ".env"
    try:
        for line in f.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    except OSError:
        pass


load_env()


def status() -> dict:
    """What the UI shows: is an AI provider configured (not whether it works)."""
    provider = os.environ.get("REQLINT_LLM", "none").lower()
    ok = provider == "ollama" or (provider == "openai" and bool(os.environ.get("REQLINT_LLM_URL")))
    return {"configured": ok, "provider": provider if ok else "none",
            "model": os.environ.get("REQLINT_LLM_MODEL", "") if ok else ""}


CACHE_PATH = os.environ.get("REQLINT_LLM_CACHE", ".llm_cache.json")
_cache: dict | None = None
MAX_CONFLICT_REQS = 60

EARS_HELP = """EARS templates:
- Ubiquitous: The <system> shall <response>.
- Event-driven: When <trigger>, the <system> shall <response>.
- State-driven: While <state>, the <system> shall <response>.
- Unwanted behaviour: If <condition>, then the <system> shall <response>.
- Optional feature: Where <feature is included>, the <system> shall <response>."""


class LLMUnavailable(Exception):
    pass


def _load_cache():
    global _cache
    if _cache is None:
        try:
            _cache = json.load(open(CACHE_PATH))
        except Exception:
            _cache = {}
    return _cache


def _save_cache():
    try:
        json.dump(_cache, open(CACHE_PATH, "w"))
    except Exception:
        pass


def call_llm(prompt: str) -> str:
    """Send a prompt, return the raw text answer. The only place that knows about providers."""
    provider = os.environ.get("REQLINT_LLM", "none").lower()
    if provider == "none":
        raise LLMUnavailable("No LLM configured (set REQLINT_LLM).")
    model = os.environ.get("REQLINT_LLM_MODEL", "llama3.1" if provider == "ollama" else "")
    try:
        if provider == "ollama":
            url = os.environ.get("REQLINT_LLM_URL", "http://localhost:11434") + "/api/generate"
            body = {"model": model, "prompt": prompt, "stream": False, "format": "json"}
            headers = {"Content-Type": "application/json"}
        elif provider == "openai":
            url = os.environ["REQLINT_LLM_URL"].rstrip("/") + "/chat/completions"
            body = {"model": model, "messages": [{"role": "user", "content": prompt}],
                    "response_format": {"type": "json_object"}, "temperature": 0}
            headers = {"Content-Type": "application/json", "Authorization": "Bearer " + os.environ.get("REQLINT_LLM_KEY", "")}
        else:
            raise LLMUnavailable(f"Unknown provider {provider}")
        data = None
        for attempt in range(RETRIES):
            try:
                req = urllib.request.Request(url, json.dumps(body).encode(), headers)
                with urllib.request.urlopen(req, timeout=60) as r:
                    data = json.loads(r.read())
                break
            except urllib.error.HTTPError as e:
                if e.code in (429, 500, 502, 503) and attempt < RETRIES - 1:
                    wait = float(e.headers.get("Retry-After") or 0) or 2 ** attempt * 2
                    time.sleep(min(wait, 30))
                    continue
                raise
        return data["response"] if provider == "ollama" else data["choices"][0]["message"]["content"]
    except LLMUnavailable:
        raise
    except Exception as e:  # network, rate limit, bad key, bad shape
        raise LLMUnavailable(str(e)) from e


def _ask_json(prompt: str):
    """Call the model with caching; return parsed JSON or raise."""
    cache = _load_cache()
    key = hashlib.sha256(prompt.encode()).hexdigest()
    if key in cache:
        return cache[key]
    raw = call_llm(prompt)
    m = re.search(r"\{.*\}", raw, re.S)
    if not m:
        raise ValueError("no JSON in answer")
    data = json.loads(m.group(0))
    cache[key] = data
    _save_cache()
    return data


def _batch_prompt(batch) -> str:
    lines = "\n".join(f"{r['id']}: {r['text']}" for r in batch)
    return f"""You review software requirements for quality. Answer with JSON only.

Requirements:
{lines}

{EARS_HELP}

Return exactly this JSON, with one item per requirement above:
{{"items": [{{"id": "<requirement id>",
  "testable": true or false,
  "problem_words": ["exact words copied from the requirement that make it untestable"],
  "reason": "one short sentence",
  "rewrite": "the requirement rewritten using one EARS template, keeping its meaning; use [value] where a number is needed"}}]}}"""


def _conflict_prompt(reqs) -> str:
    lines = "\n".join(f"{r['id']}: {r['text']}" for r in reqs)
    return f"""Find pairs of requirements that contradict each other (they cannot both be true). Answer with JSON only.

{lines}

Return exactly this JSON:
{{"conflicts": [{{"a": "<id>", "b": "<id>", "reason": "one short sentence"}}]}}
Return an empty list if there are none."""


def _span_of(phrase: str, text: str):
    i = text.lower().find(phrase.lower().strip()) if phrase and phrase.strip() else -1
    return (i, i + len(phrase.strip())) if i >= 0 else None


def _check_batch(batch) -> int:
    """One call for several requirements. Returns how many items could not be used."""
    data = _ask_json(_batch_prompt(batch))
    by_id = {r["id"]: r for r in batch}
    bad = 0
    for item in data.get("items") or []:
        r = by_id.pop(item.get("id"), None) if isinstance(item, dict) else None
        if r is None:
            bad += 1  # invented or repeated id
            continue
        _apply_item(r, item)
    return bad + len(by_id)  # requirements the model skipped


def _apply_item(r, data) -> None:
    if isinstance(data.get("rewrite"), str) and data["rewrite"].strip():
        r["rewrite"] = data["rewrite"].strip()
    if data.get("testable") is False:
        spans = [s for s in (_span_of(w, r["text"]) for w in data.get("problem_words") or [] if isinstance(w, str)) if s]
        start, end = spans[0] if spans else (0, len(r["text"]))
        if any(d["span"][0] == start and d["type"] in ("vague_term", "no_measurable_value") for d in r["defects"]):
            return  # rules already flagged this exact place
        r["defects"].append({
            "requirement_id": r["id"], "rule": "L2", "type": "not_testable", "characteristic": "verifiable",
            "span": [start, end], "text": r["text"][start:end],
            "message": str(data.get("reason") or "A test cannot show whether this is met.")[:300],
            "suggestion": r.get("rewrite", ""), "source": "llm"})


def _check_conflicts(reqs) -> None:
    by_id = {r["id"]: r for r in reqs}
    data = _ask_json(_conflict_prompt(reqs[:MAX_CONFLICT_REQS]))
    seen = set()
    for c in data.get("conflicts") or []:
        a, b = c.get("a"), c.get("b")
        if a not in by_id or b not in by_id or a == b or frozenset((a, b)) in seen:
            continue  # model invented an id
        seen.add(frozenset((a, b)))
        for x, y in ((a, b), (b, a)):
            r = by_id[x]
            r["defects"].append({
                "requirement_id": x, "rule": "L1", "type": "conflict", "characteristic": "consistent",
                "span": [0, len(r["text"])], "text": r["text"],
                "message": f"Conflicts with {y}: {str(c.get('reason') or '')[:250]}",
                "suggestion": f"Decide which of {a} and {b} is correct and remove or change the other.", "source": "llm"})


def llm_checks(reqs: list[dict], notes: list[str] | None = None) -> list[dict]:
    """Add LLM defects and rewrites. Never raises: on failure the rules-only result is kept."""
    notes = notes if notes is not None else []
    failures = 0
    for i in range(0, len(reqs), BATCH_SIZE):
        try:
            failures += _check_batch(reqs[i:i + BATCH_SIZE])
        except LLMUnavailable as e:
            notes.append(f"AI layer unavailable, showing rule results only ({e})")
            return reqs  # provider down: do not retry for every requirement
        except Exception:
            failures += len(reqs[i:i + BATCH_SIZE])  # bad JSON for this batch: skip it
    try:
        _check_conflicts(reqs)
    except LLMUnavailable as e:
        notes.append(f"Conflict check skipped ({e})")
    except Exception:
        failures += 1
    if failures:
        notes.append(f"AI answer could not be used for {failures} item(s).")
    for r in reqs:
        r["score"] = requirement_score(r["defects"])
    return reqs
