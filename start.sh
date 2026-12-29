#!/usr/bin/env bash
# Starts backend (8000) and frontend (5173). Press Ctrl+C to stop both.
cd "$(dirname "$0")"
( cd backend && . .venv/bin/activate && python -m uvicorn app.main:app --port 8000 ) &
B=$!
trap "kill $B" EXIT
cd frontend && npm run dev
