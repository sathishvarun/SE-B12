#!/usr/bin/env bash
# Run on your Mac to keep an off-server copy of the enquiry backups:  bash deploy/pull_backups.sh
# Copies new backups from the VPS into ./backups (ignored by Git).
set -euo pipefail
HOST="${HOST:-root@187.127.153.245}"
cd "$(dirname "$0")/.."
mkdir -p backups
rsync -av --ignore-existing "$HOST:/root/allyhive-backups/" backups/ 2>/dev/null || scp -p "$HOST:/root/allyhive-backups/leads-*" backups/
echo "Backups on your Mac: $(ls backups | wc -l | tr -d ' ') files in $(pwd)/backups"
