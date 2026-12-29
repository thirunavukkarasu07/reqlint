#!/usr/bin/env bash
# One-time setup (Mac/Linux): installs Python and Node packages.
set -e
cd "$(dirname "$0")/backend"
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python -m spacy download en_core_web_sm || echo "spaCy model not installed: rules still work"
[ -f .env ] || cp .env.example .env
cd ../frontend && npm install
echo "Setup done. Now run ./start.sh"
