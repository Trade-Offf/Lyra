#!/usr/bin/env bash
# Lyra – one-shot startup script
# Usage: ./start.sh [--no-frontend]
set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")" && pwd)"
VENV="$REPO_DIR/.venv"
BACKEND_DIR="$REPO_DIR/backend"
FRONTEND_DIR="$REPO_DIR/frontend"
LOG_DIR="$REPO_DIR/.logs"

mkdir -p "$LOG_DIR"
mkdir -p "$BACKEND_DIR/storage/audio" "$BACKEND_DIR/storage/exports"

# ── Activate virtualenv ────────────────────────────────────────────────────────
if [[ ! -f "$VENV/bin/activate" ]]; then
  echo "[lyra] ERROR: .venv not found. Create it first:"
  echo "  python3 -m venv .venv && .venv/bin/pip install -r backend/requirements.txt"
  exit 1
fi
source "$VENV/bin/activate"

# ── Backend ────────────────────────────────────────────────────────────────────
echo "[lyra] Starting FastAPI backend on http://localhost:8000 …"
PYTHONPATH="$REPO_DIR" uvicorn backend.main:app \
  --host 0.0.0.0 --port 8000 \
  --log-level info \
  > "$LOG_DIR/backend.log" 2>&1 &
BACKEND_PID=$!
echo "[lyra] Backend PID=$BACKEND_PID  (tail -f $LOG_DIR/backend.log)"

# ── Frontend ───────────────────────────────────────────────────────────────────
if [[ "${1:-}" != "--no-frontend" ]]; then
  if ! command -v node &>/dev/null; then
    echo "[lyra] WARNING: node not found. Skipping frontend. Install Node ≥ 18."
  else
    if [[ ! -d "$FRONTEND_DIR/node_modules" ]]; then
      echo "[lyra] Installing frontend dependencies …"
      (cd "$FRONTEND_DIR" && npm install --silent)
    fi
    echo "[lyra] Starting Vite dev server on http://localhost:5173 …"
    (cd "$FRONTEND_DIR" && npm run dev) \
      > "$LOG_DIR/frontend.log" 2>&1 &
    FRONTEND_PID=$!
    echo "[lyra] Frontend PID=$FRONTEND_PID  (tail -f $LOG_DIR/frontend.log)"
  fi
fi

# ── Teardown on Ctrl-C ────────────────────────────────────────────────────────
trap 'echo; echo "[lyra] Stopping …"; kill "$BACKEND_PID" "${FRONTEND_PID:-}" 2>/dev/null; exit 0' INT TERM

echo ""
echo "  Backend  → http://localhost:8000"
echo "  Docs     → http://localhost:8000/docs"
echo "  Frontend → http://localhost:5173"
echo ""
echo "Press Ctrl-C to stop all services."
wait
