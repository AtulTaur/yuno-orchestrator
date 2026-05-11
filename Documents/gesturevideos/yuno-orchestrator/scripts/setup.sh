#!/usr/bin/env bash
# One-shot setup: creates the Python venv, installs backend deps,
# installs frontend deps, copies .env template if needed.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

echo "▸ Yuno Orchestrator setup"
echo "  root: $ROOT"
echo

# 1. .env
if [ ! -f .env ]; then
  cp .env.example .env
  echo "✓ created .env from .env.example  ─ open it and fill in your keys"
else
  echo "✓ .env already exists"
fi

# 2. Python venv
if [ ! -d .venv ]; then
  echo "▸ creating Python venv (.venv)…"
  python3 -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate

echo "▸ installing backend deps…"
pip install --upgrade pip >/dev/null
pip install -r backend/requirements.txt

# 3. Frontend deps
echo
echo "▸ installing frontend deps…"
cd frontend
if command -v npm >/dev/null 2>&1; then
  npm install
else
  echo "✗ npm not found. Install Node.js 18+ first." >&2
  exit 1
fi
cd "$ROOT"

# 4. Initialise DB + seed
echo
echo "▸ initialising database + seeding agents/templates…"
cd backend
python -m app.seed
cd "$ROOT"

echo
echo "✓ setup complete."
echo
echo "Next:"
echo "  1. edit .env and add at minimum OPENAI_API_KEY (Telegram + Tavily are optional)"
echo "  2. run:  ./scripts/dev.sh   # starts backend (8000) + frontend (5173)"
echo "  3. open: http://localhost:5173"
