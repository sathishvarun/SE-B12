#!/usr/bin/env bash
# SK Mini Mart CRM — run it on your computer.  Usage: ./start.sh
set -e
cd "$(dirname "$0")"

if [ ! -d ".venv" ]; then
  echo "Creating the Python virtual environment (.venv)…"
  python3 -m venv .venv
fi
source .venv/bin/activate

echo "Installing / checking packages…"
pip install -q --upgrade pip
pip install -q -r requirements.txt

if [ ! -f ".env" ]; then
  cp .env.example .env
  echo "Created your settings file (.env). Mail, WhatsApp and AI keys can be added there later."
fi
if [ -f "data/owner-login.txt" ]; then
  echo "Your CEO login is in data/owner-login.txt"
fi

PORT="${PORT:-8000}"
# If another app is already using the port, move to the next free one
while lsof -nP -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; do
  echo "Port $PORT is already in use by another app — trying $((PORT + 1))…"
  PORT=$((PORT + 1))
done
echo ""
echo "  SK Mini Mart CRM is starting at http://localhost:${PORT}"
echo "  Press Ctrl+C to stop."
echo ""
# --reload: when the code in app/ changes (for example after an update), the server restarts by itself
exec uvicorn app.main:app --host 127.0.0.1 --port "${PORT}" --reload --reload-dir app
