#!/usr/bin/env bash
# Daily copy of the Dealora database (safe while running). Keeps the newest 30.
set -euo pipefail
cd /opt/dealora
python3 - <<'PY'
import sqlite3, datetime
src = sqlite3.connect("data/dealora.db")
dst = sqlite3.connect(f"backups/dealora-{datetime.date.today()}.db")
src.backup(dst); dst.close(); src.close()
PY
gzip -f backups/dealora-$(date +%F).db
ls -1t backups/dealora-*.db.gz | tail -n +31 | xargs -r rm -f
echo "$(date) backup ok"
