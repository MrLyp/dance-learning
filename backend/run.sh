#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"
if [ ! -d ".venv" ]; then
  python3 -m venv .venv
fi

source .venv/bin/activate
if [ -f ".env" ]; then
  set -a
  # shellcheck disable=SC1091
  source ".env"
  set +a
fi
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
