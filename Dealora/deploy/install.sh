#!/usr/bin/env bash
# One-command install / update of Dealora on the VPS (run as root):
#   curl -fsSL https://raw.githubusercontent.com/sathishvarun/SE-B12/main/Dealora/deploy/install.sh | bash
# Optional on first run: put ADMIN_EMAIL=you@gmail.com before "bash" so you can also sign in with Google.
# First run makes /opt/dealora/.env with fresh random secrets (never in Git) and saves the admin login
# to /root/dealora-admin.txt. Later runs pull the newest tested code and restart; data and .env are kept.
set -euo pipefail
command -v rsync >/dev/null && command -v git >/dev/null || { apt-get update -qq && apt-get install -y -qq rsync git >/dev/null; }
DOMAIN="${DOMAIN:-dealora.sathishsakthivel.tech}"
SRC=/opt/dealora-src; APP=/opt/dealora
if [ -d "$SRC/.git" ]; then git -C "$SRC" fetch -q --depth 1 origin main && git -C "$SRC" reset -q --hard origin/main; else
  git clone -q --depth 1 --filter=blob:none --sparse https://github.com/sathishvarun/SE-B12 "$SRC"
  git -C "$SRC" sparse-checkout set Dealora
fi

# Release gate: only deploy code whose tests passed on GitHub. FORCE_DEPLOY=1 skips it in an emergency.
SHA=$(git -C "$SRC" rev-parse HEAD)
if [ "${FORCE_DEPLOY:-0}" != "1" ]; then
  python3 - "$SHA" <<'PY' || { echo "Not deployed: tests failed or not finished (GitHub > Actions > Dealora tests)."; exit 1; }
import json, sys, time, urllib.request
sha = sys.argv[1]
api = "https://api.github.com/repos/sathishvarun/SE-B12/actions/workflows/dealora-ci.yml/runs"
def get(url):
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "dealora-deploy"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)["workflow_runs"]
for _ in range(60):
    runs = get(f"{api}?head_sha={sha}&per_page=5") or get(f"{api}?branch=main&status=completed&per_page=1")
    if not runs:
        print("Release gate: waiting for the test run..."); time.sleep(15); continue
    run = runs[0]
    if run["status"] != "completed":
        print("Release gate: tests still running..."); time.sleep(15); continue
    print(f"Release gate: tests {run['conclusion']} ({run['html_url']})")
    sys.exit(0 if run["conclusion"] == "success" else 1)
sys.exit(1)
PY
fi

mkdir -p "$APP"
rsync -a --delete --exclude .env --exclude deploy/.env --exclude data --exclude backups "$SRC/Dealora/" "$APP/"
cd "$APP"
mkdir -p data backups && chown -R 1000:1000 data
rnd() { python3 -c "import secrets;print(secrets.token_urlsafe($1))"; }
if [ ! -f .env ]; then
  PW=$(rnd 15); EMAIL="${ADMIN_EMAIL:-admin@$DOMAIN}"
  cat > .env <<ENV
BASE_URL=https://$DOMAIN
SECRET_KEY=$(rnd 48)
COMPANY_NAME=${COMPANY_NAME:-My Company}
ADMIN_NAME=Admin
ADMIN_EMAIL=$EMAIL
ADMIN_PASSWORD=$PW
AI_MODEL=claude-opus-5-5
TIMEZONE=Asia/Kolkata
ENV
  printf 'Dealora admin\nURL: https://%s\nEmail: %s\nPassword: %s\n' "$DOMAIN" "$EMAIL" "$PW" > /root/dealora-admin.txt
  chmod 600 .env /root/dealora-admin.txt
  echo "Created .env. Admin login saved in /root/dealora-admin.txt"
fi
echo "DOMAIN=$DOMAIN" > deploy/.env
cd deploy
docker compose up -d --build
# Daily database backup at 03:15 India time, keeps 30 days
echo "45 21 * * * root bash /opt/dealora/deploy/backup.sh >> /opt/dealora/backups/backup.log 2>&1" > /etc/cron.d/dealora-backup
chmod 644 /etc/cron.d/dealora-backup
docker image prune -f >/dev/null
echo "Dealora is starting at https://$DOMAIN"
