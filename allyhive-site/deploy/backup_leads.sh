#!/usr/bin/env bash
# Nightly backup of the enquiries database (runs on the VPS from cron; connect_domain_traefik.sh installs it).
# Keeps 14 daily copies in /root/allyhive-backups. Copy them to your Mac with deploy/pull_backups.sh (off-server copy).
# With BACKUP_PASSPHRASE set in .env, each copy is encrypted (AES-256). To open one later:
#   openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -in leads-DATE.db.enc -out leads.db   (asks for the passphrase)
set -euo pipefail
APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
API=allyhive-api
DEST=/root/allyhive-backups
mkdir -p "$DEST" && chmod 700 "$DEST"
STAMP=$(date +%Y-%m-%d)
umask 077
# sqlite's own backup API gives a consistent copy even while the site is taking new enquiries
docker exec "$API" python -c "import sqlite3; s=sqlite3.connect('/data/leads.db'); d=sqlite3.connect('/data/backup-tmp.db'); s.backup(d); d.close(); s.close()"
docker cp "$API:/data/backup-tmp.db" "$DEST/leads-$STAMP.db"
docker exec "$API" rm -f /data/backup-tmp.db
BACKUP_PASSPHRASE="$(grep -E '^BACKUP_PASSPHRASE=' "$APP_DIR/.env" 2>/dev/null | cut -d= -f2- || true)"
if [ -n "$BACKUP_PASSPHRASE" ]; then
  export BACKUP_PASSPHRASE
  openssl enc -aes-256-cbc -pbkdf2 -iter 200000 -salt -pass env:BACKUP_PASSPHRASE -in "$DEST/leads-$STAMP.db" -out "$DEST/leads-$STAMP.db.enc"
  shred -u "$DEST/leads-$STAMP.db" 2>/dev/null || rm -f "$DEST/leads-$STAMP.db"
  echo "Encrypted backup saved: $DEST/leads-$STAMP.db.enc"
else
  echo "Backup saved (not encrypted; set BACKUP_PASSPHRASE in .env): $DEST/leads-$STAMP.db"
fi
find "$DEST" -name 'leads-*.db*' -mtime +14 -delete
