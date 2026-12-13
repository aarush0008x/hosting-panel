#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail

# Runs a named Cloudflare Tunnel inside tmux session 'panel-tunnel'.
# Usage: bash scripts/termux-tunnel.sh <tunnel-name>

TUNNEL_NAME="${1:-hosting-panel}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
LOG_DIR="${PROJECT_ROOT}/var/logs"
mkdir -p "${LOG_DIR}"

if ! command -v cloudflared >/dev/null 2>&1; then
  echo "cloudflared is not installed. Run: pkg install -y cloudflared"
  exit 1
fi

if tmux has-session -t panel-tunnel 2>/dev/null; then
  echo "panel-tunnel tmux session already running."
  exit 0
fi

tmux new-session -d -s panel-tunnel \
  "exec cloudflared tunnel run '${TUNNEL_NAME}' >> '${LOG_DIR}/cloudflared.log' 2>&1"
echo "Started panel-tunnel (${TUNNEL_NAME}) in tmux."
