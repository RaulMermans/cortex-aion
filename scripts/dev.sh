#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

API_HOST="${CORTEX_API_HOST:-127.0.0.1}"
API_PORT="${CORTEX_API_PORT:-8000}"
WEB_PORT="${CORTEX_WEB_PORT:-3000}"
export CORTEX_MODE="${CORTEX_MODE:-demo}"
export API_INTERNAL_URL="${API_INTERNAL_URL:-http://${API_HOST}:${API_PORT}}"

PYTHON_BIN="${PYTHON_BIN:-python3}"
if [[ -x "$ROOT/.venv/bin/python" ]]; then
  PYTHON_BIN="$ROOT/.venv/bin/python"
fi

"$PYTHON_BIN" scripts/migrate.py
"$PYTHON_BIN" scripts/seed_workspaces.py

"$PYTHON_BIN" -m uvicorn app.main:app --reload --host "$API_HOST" --port "$API_PORT" &
API_PID=$!
cleanup() {
  kill "$API_PID" "$WEB_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

(cd "$ROOT/apps/web" && npm run dev -- --hostname 127.0.0.1 --port "$WEB_PORT") &
WEB_PID=$!

echo "API  http://${API_HOST}:${API_PORT}  (legacy /legacy)"
echo "Web  http://127.0.0.1:${WEB_PORT}"
wait
