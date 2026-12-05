#!/usr/bin/env bash
# Start Kural: creates the virtual environment on first run, installs packages, backs up the database, starts the server.
set -e
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
  echo "First run: creating virtual environment..."
  python3 -m venv .venv
fi
source .venv/bin/activate
pip install -q --disable-pip-version-check -r requirements.txt
[ -f .env ] || { cp .env.example .env; echo "Created .env from .env.example (demo mode until you add ANTHROPIC_API_KEY)."; }
[ -f data/sample_petitions_week49.csv ] || python tools/make_sample.py
# build the voiced tour videos once (needs internet + OPENAI_API_KEY); the site falls back to captions-only videos
if grep -qE '^OPENAI_API_KEY=.+' .env && ! python -c "import json,sys;d=json.load(open('web/assets/tour/voiced.json'));sys.exit(0 if all(d.get(k) for k in ('en','ta','hi')) else 1)" 2>/dev/null; then
  echo "Building the tour video voice-over (English, Tamil, Hindi) — first time only, about 2 minutes..."
  python tools/video/make_voiceover.py || echo "Voice-over could not be built now; the site keeps the captions-only video. Run: python tools/video/make_voiceover.py"
elif [ -n "$(find web/assets/tour -name '*.jpg' -newer web/assets/kural-tour-en.mp4 2>/dev/null | head -1)" ]; then
  echo "Updating the tour video with the new screens (keeps the recorded voice)..."
  python tools/video/make_voiceover.py --rebuild || true
fi
mkdir -p backups
if [ -f data/kural.db ]; then
  cp data/kural.db "backups/kural-$(date +%Y%m%d).db"
  ls -1t backups/kural-*.db 2>/dev/null | tail -n +31 | while read -r old; do rm -f -- "$old"; done
fi
PORT=$(grep -E '^PORT=' .env | cut -d= -f2 || true); PORT=${PORT:-8040}
# stop an older Kural server still running on this port (after an update), so the new code is used
OLD=$(lsof -ti tcp:"$PORT" 2>/dev/null || true)
if [ -n "$OLD" ]; then echo "Stopping the old server on port $PORT..."; kill $OLD 2>/dev/null; sleep 1; fi
echo ""
echo "Kural is starting on http://localhost:$PORT"
[ -f data/admin-login.txt ] && echo "Admin login is in data/admin-login.txt (created on first run)."
exec uvicorn app.main:app --host 127.0.0.1 --port "$PORT"
