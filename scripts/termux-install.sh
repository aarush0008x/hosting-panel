#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail

# Setup script for running the Hosting Control Plane on Android via Termux (ARM64).
# Usage: bash scripts/termux-install.sh

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

echo "[1/6] Updating Termux packages..."
pkg update -y
pkg upgrade -y

echo "[2/6] Installing runtime and build dependencies..."
pkg install -y \
  python \
  python-pip \
  nodejs-lts \
  git \
  openssl \
  libffi \
  clang \
  make \
  pkg-config \
  rust \
  binutils \
  postgresql \
  redis \
  tmux \
  termux-services || true

echo "[3/6] Initializing PostgreSQL data directory (if not already initialized)..."
PGDATA="${PREFIX}/var/lib/postgresql"
if [ ! -d "${PGDATA}" ] || [ -z "$(ls -A "${PGDATA}" 2>/dev/null || true)" ]; then
  mkdir -p "${PGDATA}"
  initdb "${PGDATA}"
fi

echo "[4/6] Setting up Python backend virtual environment..."
cd "${PROJECT_ROOT}/backend"
if [ ! -d ".venv" ]; then
  python -m venv .venv
fi
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

echo "[5/6] Preparing .env if missing..."
cd "${PROJECT_ROOT}"
if [ ! -f ".env" ]; then
  cp .env.example .env
  RANDOM_SECRET="$(python -c 'import secrets; print(secrets.token_hex(48))')"
  sed -i "s|dev-only-insecure-secret-change-in-production-minimum-32-chars|${RANDOM_SECRET}|g" .env
  echo "Generated .env with a random SECRET_KEY. Review .env before exposing externally."
fi

echo "[6/6] Running Alembic migrations, seeding RBAC, and building Next.js frontend..."
cd "${PROJECT_ROOT}/backend"
alembic upgrade head
python -m app.cli seed

cd "${PROJECT_ROOT}/frontend"
npm install --no-audit --no-fund
npm run build

echo ""
echo "Installation complete."
echo "Next:"
echo "  1. Create a Platform Owner account:"
echo "     cd ${PROJECT_ROOT}/backend && source .venv/bin/activate && python -m app.cli create-owner --email you@example.com --name 'Owner'"
echo "  2. Start 24/7 services:"
echo "     bash ${PROJECT_ROOT}/scripts/termux-start.sh"
