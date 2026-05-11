#!/usr/bin/env bash
# Runs the backend (uvicorn :8000) and the frontend (vite :5173) together.
# Ctrl-C stops both.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [ ! -d .venv ]; then
  echo "✗ no .venv found. Run ./scripts/setup.sh first." >&2
  exit 1
fi

# shellcheck disable=SC1091
source .venv/bin/activate

# Load env so the backend can see OPENAI_API_KEY etc. without extra plumbing
if [ -f .env ]; then
  set -o allexport
  # shellcheck disable=SC1091
  source .env
  set +o allexport
fi

cleanup() {
  echo
  echo "▸ stopping…"
  # Kill the whole process group
  trap - INT TERM EXIT
  kill 0 2>/dev/null || true
}
trap cleanup INT TERM EXIT

# Backend
(
  cd backend
  echo "▸ backend  → http://localhost:8000  (docs: /docs)"
  exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
) &

# Frontend
(
  cd frontend
  echo "▸ frontend → http://localhost:5173"
  exec npm run dev -- --host
) &

wait
