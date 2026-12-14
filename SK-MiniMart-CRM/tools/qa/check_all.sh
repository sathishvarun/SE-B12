#!/usr/bin/env bash
# Full check before anything goes live: a brand-new virtual environment built ONLY from requirements.txt
# (catches a library that is missing on the server), every test, and every import of every app file.
# Usage: ./tools/qa/check_all.sh            (add a PostgreSQL URL as TEST_DATABASE_URL to test against Postgres too)
set -euo pipefail
cd "$(dirname "$0")/../.."
ENV=$(mktemp -d)/venv
python3 -m venv "$ENV"
"$ENV/bin/pip" install -q --upgrade pip
"$ENV/bin/pip" install -q -r requirements.txt
echo "1/3 Every app module imports with only requirements.txt installed"
"$ENV/bin/python" - <<'PY'
import importlib, pkgutil, app
bad = []
for m in pkgutil.walk_packages(app.__path__, "app."):
    try:
        importlib.import_module(m.name)
    except Exception as e:
        bad.append(f"{m.name}: {e}")
print("\n".join(bad) or "   all modules import fine")
raise SystemExit(1 if bad else 0)
PY
echo "2/3 Tests (SQLite)"
"$ENV/bin/python" -m pytest -q
if [ -n "${TEST_DATABASE_URL:-}" ]; then
  echo "3/3 Tests (PostgreSQL with row-level security)"
  "$ENV/bin/python" -m pytest -q
else
  echo "3/3 PostgreSQL run skipped (set TEST_DATABASE_URL to include it)"
fi
rm -rf "$(dirname "$ENV")"
echo "All checks passed."
