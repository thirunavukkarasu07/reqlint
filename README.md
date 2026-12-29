# ReqLint

Checks a software requirements document (SRS) for vague, untestable, compound or open-ended requirements,
shows them highlighted, suggests fixes and gives a quality score.

## Run it
Easiest: run `setup.sh` once, then `start.sh` (Windows: `setup.bat`, then `start.bat`). Manual steps:

Backend (Python 3.11+):
```
cd backend
pip install -r requirements.txt
python -m spacy download en_core_web_sm     # optional: rules still work without it
python -m uvicorn app.main:app --port 8000
```
Frontend:
```
cd frontend
npm install
npm run dev        # open http://localhost:5173
```
Command line: `cd backend && python -m app.cli ../samples/demo_srs.txt`

## Tests
`cd backend && python -m pytest -q`

## Layout
- `backend/app/splitter.py`  splits a document into requirements
- `backend/app/rules/`       rules R1-R12
- `backend/app/scoring.py`   score = 100 minus weighted penalties
- `backend/app/llm.py`       AI layer: conflicts, testability, EARS rewrites, with fallback
- `backend/app/report.py`    PDF report
- `backend/app/check_samples.py` found/missed/extra report against `samples/requirements.csv`
- `backend/app/engine.py`    `analyze(text, mode)`, the one function the API calls
- `backend/app/main.py`      FastAPI routes; `db.py` SQLite tables; `reader.py` docx/pdf/txt reading
- `frontend/`                React upload and results pages
- `samples/`                 demo SRS

## AI layer (optional)
Without configuration, "Rules + AI" mode falls back to rules only and shows a note. To switch the AI on, set environment
variables before starting the backend:

```
# Any OpenAI-compatible service (Gemini, Groq, OpenRouter...): use that provider's base URL, key and model name
export REQLINT_LLM=openai REQLINT_LLM_URL=https://.../v1 REQLINT_LLM_KEY=... REQLINT_LLM_MODEL=...
# or a local model with Ollama (ollama pull llama3.1)
export REQLINT_LLM=ollama REQLINT_LLM_MODEL=llama3.1
```
Easier: copy `backend/.env.example` to `backend/.env` and fill it in (the backend reads it on start; `/health` and the upload page show whether AI is set up).
Several requirements go in one call (5 per call) and rate-limit errors (429) are retried with a wait.
Answers are cached in `.llm_cache.json`, must be valid JSON, conflict ids are checked, and any failure keeps the rule results.
Check the provider's current free-tier limits before the demo.

## Checking quality
`cd backend && python -m app.check_samples --split dev` (add `--split test` rarely, `--mode hybrid` to include the AI).
Fresh split (`--split fresh`, 44 items written after the rules were tuned): first run F1 0.75 (precision 0.82, recall 0.69);
after fixing the problems it showed, 0.87 on the same items (optimistic now). All 102 items: F1 0.94.
The first run on the held-back split scored F1 0.90 (precision 0.93, recall 0.87); two real bugs it exposed were then fixed,
so that split is no longer fully unseen. Add new requirements to `samples/requirements.csv` (split = test) for a fresh check.
Known limitation: the rules are word lists plus patterns, so they miss problems that need meaning (use the AI mode for those).

## Pages and routes
Upload (`#/`), results (`#/doc/ID`) with highlights, fixes, rewrites and PDF download, dashboard (`#/dashboard`).
Routes: POST /documents, POST /documents/{id}/analyze, GET /documents/{id}/results, GET /documents/{id}/report.pdf,
PATCH /defects/{id}, GET /documents, GET /stats.
