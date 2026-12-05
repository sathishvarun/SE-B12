#!/usr/bin/env bash
# Starts Kanakku. First run: creates the virtual environment, installs packages and makes .env.
set -e
cd "$(dirname "$0")"

if [ ! -d .venv ]; then
  echo "Creating the virtual environment (first run only)..."
  python3 -m venv .venv
fi
source .venv/bin/activate
if [ ! -f .venv/.installed ] || [ requirements.txt -nt .venv/.installed ]; then
  echo "Installing packages..."
  pip install -q --upgrade pip
  pip install -q -r requirements.txt
  touch .venv/.installed
fi

if [ ! -f .env ]; then
  cp .env.example .env
  echo "Created .env. Add your OPENAI_API_KEY there."
fi
if ! grep -q '^SECRET_KEY=.\{32,\}' .env; then
  KEY=$(python3 -c "import secrets;print(secrets.token_urlsafe(48))")
  sed -i.bak "s|^SECRET_KEY=.*|SECRET_KEY=$KEY|" .env && rm -f .env.bak
fi
if ! grep -q '^ADMIN_PASSWORD=.\{12,\}' .env; then
  PW=$(python3 -c "import secrets;print('Kk-'+secrets.token_urlsafe(12)+'9')")
  sed -i.bak "s|^ADMIN_PASSWORD=.*|ADMIN_PASSWORD=$PW|" .env && rm -f .env.bak
  echo "A new admin password was written to .env (ADMIN_PASSWORD)."
fi

# daily backup of the database (keeps the last 30)
mkdir -p backups data
if [ -f data/kanakku.db ]; then
  TODAY=$(date +%Y-%m-%d)
  [ -f "backups/kanakku-$TODAY.db" ] || python3 -c "import sqlite3;s=sqlite3.connect('data/kanakku.db');d=sqlite3.connect('backups/kanakku-$TODAY.db');s.backup(d)"
  ls -1t backups/kanakku-*.db 2>/dev/null | tail -n +31 | xargs -r rm -f 2>/dev/null || true
fi

PORT=${PORT:-8000}
HTTPS_MODE=0
if [ "$1" = "--https" ]; then
  HTTPS_MODE=1
  PORT=${PORT_HTTPS:-8443}
  mkdir -p data/certs
  if [ ! -f data/certs/localhost.pem ]; then
    echo "Creating a local HTTPS certificate for localhost (first time only)..."
    openssl req -x509 -newkey rsa:2048 -nodes -days 825 -subj "/CN=localhost" \
      -addext "subjectAltName=DNS:localhost,IP:127.0.0.1" \
      -keyout data/certs/localhost-key.pem -out data/certs/localhost.pem >/dev/null 2>&1
  fi
fi
# Stop an older Kanakku server that is still holding the port (otherwise the old version keeps answering)
for PID in $(lsof -ti tcp:"${PORT}" 2>/dev/null); do
  if ps -p "${PID}" -o command= | grep -q "uvicorn"; then
    echo "Stopping the old Kanakku server (process ${PID}) on port ${PORT}..."
    kill "${PID}" 2>/dev/null || true
  fi
done
# give it up to 10 seconds to shut down, then force it
for i in 1 2 3 4 5 6 7 8 9 10; do
  lsof -ti tcp:"${PORT}" >/dev/null 2>&1 || break
  sleep 1
done
for PID in $(lsof -ti tcp:"${PORT}" 2>/dev/null); do
  if ps -p "${PID}" -o command= | grep -q "uvicorn"; then
    kill -9 "${PID}" 2>/dev/null || true
  fi
done
sleep 1
if lsof -ti tcp:"${PORT}" >/dev/null 2>&1; then
  echo "Port ${PORT} is used by another program. Close it, or run: PORT=8001 ./start.sh"
  exit 1
fi
echo ""
if [ "$HTTPS_MODE" = "1" ]; then
  echo "Kanakku is starting at https://localhost:${PORT}  (press Ctrl+C to stop)"
  echo "Your browser will warn once because this certificate is made on your Mac. Click Advanced, then Proceed."
  APP_URL="https://localhost:${PORT}" exec uvicorn app.main:app --host 127.0.0.1 --port "$PORT" \
    --ssl-keyfile data/certs/localhost-key.pem --ssl-certfile data/certs/localhost.pem
fi
echo "Kanakku is starting at http://localhost:${PORT}  (press Ctrl+C to stop)"
echo "For HTTPS on your Mac run: ./start.sh --https"
exec uvicorn app.main:app --host 127.0.0.1 --port "$PORT" --proxy-headers
