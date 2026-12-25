#!/usr/bin/env bash
# Run the website AND the forms backend on your Mac:  bash start.sh  ->  http://localhost:8620
# First run creates a virtual environment (.venv) and installs what the backend needs.
# Form details are saved in data/leads.db. Email/WhatsApp alerts work once .env has your keys (see README).
cd "$(dirname "$0")" || exit 1
PORT=8620
OLD=$(lsof -ti tcp:$PORT -sTCP:LISTEN 2>/dev/null)
if [ -n "$OLD" ] && ps -o command= -p $OLD 2>/dev/null | grep -qE "http.server|uvicorn"; then
  echo "Stopping the old preview on port $PORT..."; kill $OLD 2>/dev/null; sleep 1
fi
while lsof -ti tcp:$PORT -sTCP:LISTEN >/dev/null 2>&1; do PORT=$((PORT+1)); done

if [ ! -d .venv ]; then
  echo "First run: creating .venv and installing the backend (one minute)..."
  python3 -m venv .venv || exit 1
fi
source .venv/bin/activate
python -c "import fastapi, uvicorn, fpdf, uharfbuzz" 2>/dev/null || pip install -q -r api/requirements.txt || exit 1
[ -f .env ] || { cp .env.example .env; echo "Created .env from .env.example. Add your email/WhatsApp keys there when ready."; }

SITE="http://localhost:$PORT" python build.py || exit 1
echo ""
echo "Website:  http://localhost:$PORT"
echo "Admin:    http://localhost:$PORT/admin/   (needs ADMIN_USER and ADMIN_PASSWORD_HASH in .env)"
echo "Press Ctrl+C here to stop."
(sleep 2; open "http://localhost:$PORT" 2>/dev/null) &
SITE_URL="http://localhost:$PORT" exec uvicorn api.dev:app --host 127.0.0.1 --port "$PORT" --log-level warning
