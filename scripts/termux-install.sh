#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail

# Setup script for running the Hosting Control Plane on Android via Termux (ARM64).
# Usage: bash scripts/termux-install.sh

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

echo "[1/6] Updating Termux packages..."
if ! pkg update -y; then
  echo ""
  echo "Termux mirror update failed (mirror sync in progress or unreachable)."
  echo "Run: termux-change-repo  (select Cloudflare CDN / another mirror), then re-run this script."
  exit 1
fi
pkg upgrade -y

echo "[2/6] Installing runtime and prebuilt Termux packages..."
pkg install -y \
  python \
  python-pip \
  nodejs-lts \
  git \
  openssl \
  libffi \
  clang \
  make \
  cmake \
  ninja \
  pkg-config \
  rust \
  binutils \
  postgresql \
  redis \
  tmux \
  termux-services || true

# Install Termux-patched native Python packages so ABI3 extensions link cleanly against Termux libpython
for pkg_name in python-cryptography python-cffi python-argon2-cffi python-pydantic-core python-pydantic python-pyyaml; do
  pkg install -y "${pkg_name}" || true
done

echo "[3/6] Initializing PostgreSQL data directory (if not already initialized)..."
PGDATA="${PREFIX}/var/lib/postgresql"
if [ ! -d "${PGDATA}" ] || [ -z "$(ls -A "${PGDATA}" 2>/dev/null || true)" ]; then
  mkdir -p "${PGDATA}"
  initdb "${PGDATA}"
fi

echo "[4/6] Setting up Python backend virtual environment..."
cd "${PROJECT_ROOT}/backend"
if [ ! -d ".venv" ]; then
  python -m venv --system-site-packages .venv
fi
source .venv/bin/activate
pip install --upgrade pip setuptools wheel

# Remove any pip-built cryptography inside .venv that can shadow Termux's patched python-cryptography
# (prevents Android dlopen symbol errors like `cannot locate symbol "PyLong_Type"`)
if python -c "import sys; sys.path = [p for p in sys.path if '.venv' not in p]; import cryptography" 2>/dev/null; then
  pip uninstall -y cryptography >/dev/null 2>&1 || true
fi

TMP_REQS="$(mktemp)"
sed -e 's/^psycopg\[binary\]/psycopg/' \
    -e 's/^uvicorn\[standard\]/uvicorn/' \
    -e '/^ruff==/d' \
    requirements.txt > "${TMP_REQS}"

# Skip reinstalling packages already provided cleanly by Termux system-site-packages
for mod_pkg in "cryptography:cryptography" "argon2:argon2-cffi" "pydantic_core:pydantic-core" "yaml:PyYAML"; do
  mod="${mod_pkg%%:*}"
  pkg="${mod_pkg##*:}"
  if python -c "import ${mod}" 2>/dev/null; then
    sed -i "/^${pkg}==/d" "${TMP_REQS}"
  fi
done

pip install --prefer-binary -r "${TMP_REQS}"
rm -f "${TMP_REQS}"

# Verify cryptography + jwt load cleanly before running migrations/CLI
python -c "import jwt, cryptography, argon2; print('Crypto stack OK')"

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
