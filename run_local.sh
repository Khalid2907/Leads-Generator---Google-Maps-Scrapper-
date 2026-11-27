#!/usr/bin/env bash
# MapLead local launcher: FastAPI backend (port 8088) + Next.js frontend (port 3001)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"

# --- Backend ---------------------------------------------------------------
cd "$ROOT/apps/api"
if [ ! -x .venv/bin/uvicorn ]; then
  python3 -c 'import sys; sys.exit(sys.version_info < (3, 12))' || {
    echo "Python 3.12 or later is required" >&2
    exit 1
  }
  python3 -m venv .venv
  .venv/bin/pip install -e .
fi
cleanup() {
  kill "${BACKEND_PID:-}" "${FRONTEND_PID:-}" 2>/dev/null || true
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

.venv/bin/uvicorn app.main:app \
  --host 127.0.0.1 --port 8088 --reload &
BACKEND_PID=$!

# --- Frontend --------------------------------------------------------------
cd "$ROOT/apps/web"
[ -d node_modules ] || npm ci
node node_modules/next/dist/bin/next dev --hostname 127.0.0.1 --port 3001 &
FRONTEND_PID=$!

echo "Backend : http://127.0.0.1:8088/docs"
echo "Frontend: http://localhost:3001"
wait
