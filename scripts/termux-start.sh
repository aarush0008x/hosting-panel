#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail

# Starts the Control Plane 24/7 on Android Termux using tmux + termux-wake-lock.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
LOG_DIR="${PROJECT_ROOT}/var/logs"
mkdir -p "${LOG_DIR}"

# Prevent Android Doze from killing background processes
if command -v termux-wake-lock >/dev/null 2>&1; then
  termux-wake-lock || true
fi

# Load .env if present
if [ -f "${PROJECT_ROOT}/.env" ]; then
  set -a
  # shellcheck disable=SC1091
  source "${PROJECT_ROOT}/.env"
  set +a
fi

# Start PostgreSQL if DATABASE_URL targets postgresql
if [[ "${DATABASE_URL:-}" == postgresql* ]] && command -v pg_ctl >/dev/null 2>&1; then
  PGDATA="${PREFIX}/var/lib/postgresql"
  if [ -d "${PGDATA}" ] && ! pg_ctl -D "${PGDATA}" status >/dev/null 2>&1; then
    pg_ctl -D "${PGDATA}" -l "${LOG_DIR}/postgres.log" start
  fi
fi

# Start Redis if installed and not already running
if command -v redis-server >/dev/null 2>&1 && command -v redis-cli >/dev/null 2>&1; then
  if ! redis-cli ping >/dev/null 2>&1; then
    redis-server --daemonize yes --logfile "${LOG_DIR}/redis.log"
  fi
fi

# Start Backend in tmux session
if tmux has-session -t panel-backend 2>/dev/null; then
  echo "panel-backend tmux session already running."
else
  tmux new-session -d -s panel-backend \
    "cd '${PROJECT_ROOT}/backend' && source .venv/bin/activate && exec uvicorn app.main:app --host 127.0.0.1 --port 8000 >> '${LOG_DIR}/backend.log' 2>&1"
  echo "Started panel-backend on 127.0.0.1:8000"
fi

# Start Frontend in tmux session (binds 0.0.0.0:3000 for LAN / tunnel access)
if tmux has-session -t panel-frontend 2>/dev/null; then
  echo "panel-frontend tmux session already running."
else
  tmux new-session -d -s panel-frontend \
    "cd '${PROJECT_ROOT}/frontend' && exec npx next start -H 0.0.0.0 -p 3000 >> '${LOG_DIR}/frontend.log' 2>&1"
  echo "Started panel-frontend on 0.0.0.0:3000"
fi

echo ""
echo "Control Plane is running."
echo "Logs: ${LOG_DIR}"
echo "Attach logs: tmux attach -t panel-backend  (or panel-frontend)"
echo "Stop all:    bash ${PROJECT_ROOT}/scripts/termux-stop.sh"
