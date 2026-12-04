#!/usr/bin/env bash
# Kalam: one command to set up and run.
#   ./start.sh          set up (first time) and start the app on http://localhost:8000
#   ./start.sh test     run the automated tests
set -euo pipefail
cd "$(dirname "$0")"

# 1. Pick a Python that CrewAI supports (3.10 to 3.13)
PY=""
for c in python3.12 python3.13 python3.11 python3.10 python3; do
  if command -v "$c" >/dev/null 2>&1; then
    v=$("$c" -c 'import sys;print(sys.version_info[0]*100+sys.version_info[1])')
    if [ "$v" -ge 310 ] && [ "$v" -le 313 ]; then PY="$c"; break; fi
  fi
done
if [ -z "$PY" ]; then
  echo "Kalam needs Python 3.10 to 3.13. Install Python 3.12 from python.org, then run ./start.sh again."
  exit 1
fi

# 2. Virtual environment and packages (first run takes a few minutes)
if [ ! -d .venv ]; then
  echo "Creating the virtual environment with $PY ..."
  "$PY" -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate
if [ ! -f .venv/.installed ] || [ requirements.txt -nt .venv/.installed ]; then
  echo "Installing packages ..."
  python -m pip install --upgrade pip -q
  python -m pip install -r requirements.txt -q
  touch .venv/.installed
fi

# 3. Settings file
if [ ! -f .env ]; then
  cp .env.example .env
  echo "Created .env from .env.example"
fi
if ! grep -q '^SECRET_KEY=.\{32,\}' .env; then
  key=$(python -c 'import secrets;print(secrets.token_urlsafe(48))')
  sed -i.bak "s|^SECRET_KEY=.*|SECRET_KEY=$key|" .env && rm -f .env.bak
  echo "Generated a SECRET_KEY in .env"
fi
grep -q '^ANTHROPIC_API_KEY=.\+' .env || echo "Note: ANTHROPIC_API_KEY is empty in .env. Research won't run until you add it."
grep -q '^SERPAPI_API_KEY=.\+' .env || echo "Note: SERPAPI_API_KEY is empty in .env. Research won't run until you add it."

if [ "${1:-}" = "test" ]; then
  python -m pytest -q
  exit $?
fi

# 4. Run
mkdir -p data
echo ""
echo "Kalam is starting on http://localhost:8000  (press Ctrl+C to stop)"
exec python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
