#!/usr/bin/env bash
# Starts Dealora. First run creates the virtual environment and installs everything.
set -e
cd "$(dirname "$0")"

if [ ! -d .venv ]; then
  echo "Creating virtual environment (.venv)…"
  python3 -m venv .venv
fi
source .venv/bin/activate
pip install -q --upgrade pip >/dev/null
pip install -q -r requirements.txt

if [ ! -f .env ] || ! grep -q '^ADMIN_EMAIL=' .env; then
  echo
  echo "No admin login yet. Running ./set-keys.sh first…"
  ./set-keys.sh
fi

PORT=$(grep -E '^PORT=' .env | cut -d= -f2); PORT=${PORT:-8640}
echo
echo "Dealora is running →  http://localhost:${PORT}"
echo "Stop it with Ctrl+C"
exec uvicorn app.main:app --host 127.0.0.1 --port "$PORT"
