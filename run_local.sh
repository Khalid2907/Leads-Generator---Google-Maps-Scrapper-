#!/usr/bin/env bash
# MapLead local launcher: FastAPI backend (port 8088) + Next.js frontend (port 3001)
set -e
ROOT="$(cd "$(dirname "$0")" && pwd)"

# --- Backend ---------------------------------------------------------------
cd "$ROOT/apps/api"
if [ ! -x .venv/bin/uvicorn ]; then
  python3 -m venv .venv
  .venv/bin/pip install -e .
fi
APP_MODE=${APP_MODE:-demo} .venv/bin/uvicorn app.main:create_app --factory \
  --host 127.0.0.1 --port 8088 --reload &
BACKEND_PID=$!

# --- Frontend --------------------------------------------------------------
cd "$ROOT/apps/web"
[ -d node_modules ] || npm ci
npx next dev --port 3001 &
FRONTEND_PID=$!

echo "Backend : http://127.0.0.1:8088/docs"
echo "Frontend: http://localhost:3001"
trap 'echo "Stopping..."; kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; exit 0' INT TERM
wait
