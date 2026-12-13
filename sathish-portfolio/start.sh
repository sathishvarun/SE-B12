#!/usr/bin/env bash
# Rebuild and preview:  ./start.sh  ->  http://localhost:8600
cd "$(dirname "$0")"
python3 build.py
PORT="${PORT:-8600}"
lsof -ti tcp:$PORT | xargs kill 2>/dev/null
echo "Preview: http://localhost:$PORT   (Ctrl+C to stop)"
cd dist && python3 -m http.server "$PORT" --bind 127.0.0.1
