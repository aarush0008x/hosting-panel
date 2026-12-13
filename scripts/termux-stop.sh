#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail

for sess in panel-frontend panel-backend panel-tunnel; do
  if tmux has-session -t "${sess}" 2>/dev/null; then
    tmux kill-session -t "${sess}"
    echo "Stopped ${sess}"
  fi
done

if command -v termux-wake-unlock >/dev/null 2>&1; then
  termux-wake-unlock || true
fi

echo "Control Plane services stopped."
