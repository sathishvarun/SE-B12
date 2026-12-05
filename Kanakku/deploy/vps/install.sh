#!/usr/bin/env bash
# Kanakku on the VPS: one command to install or update, with HTTPS (free Let's Encrypt SSL) through the Traefik
# that already runs there.
#   curl -fsSL https://raw.githubusercontent.com/sathishvarun/SE-B12/main/Kanakku/deploy/vps/install.sh | bash
# First run: makes /opt/kanakku/.env with fresh random secrets, asks for the OpenAI key (typed, not shown) and saves
# the logins in /root/kanakku-admin.txt. Later runs: newest code, same data.
set -euo pipefail
DOMAIN="${DOMAIN:-kanakku.sathishsakthivel.tech}"
NAME=kanakku
SRC=/opt/kanakku-src; APP=/opt/kanakku
step() { echo; echo "==> $*"; }
command -v rsync >/dev/null && command -v git >/dev/null || { apt-get update -qq && apt-get install -y -qq rsync git >/dev/null; }

step "1/6  Getting the newest Kanakku code"
if [ -d "$SRC/.git" ]; then git -C "$SRC" fetch -q --depth 1 origin main && git -C "$SRC" reset -q --hard origin/main; else
  git clone -q --depth 1 --filter=blob:none --sparse https://github.com/sathishvarun/SE-B12 "$SRC"
  git -C "$SRC" sparse-checkout set Kanakku
fi
mkdir -p "$APP/data"
rsync -a --delete --exclude .env --exclude data "$SRC/Kanakku/" "$APP/"
cd "$APP"

step "2/6  Settings (.env)"
rnd() { python3 -c "import secrets;print(secrets.token_urlsafe($1))"; }
set_kv() { if grep -q "^$1=" .env; then sed -i "s|^$1=.*|$1=$2|" .env; else echo "$1=$2" >> .env; fi; }
if [ ! -f .env ]; then
  cp .env.example .env
  ADMINPW="Kk-$(rnd 14)9"; DEMOPW="Demo-$(rnd 9)7"
  set_kv SECRET_KEY "$(rnd 48)"
  set_kv ADMIN_EMAIL "admin@kanakku.local"; set_kv ADMIN_PASSWORD "$ADMINPW"; set_kv DEMO_PASSWORD "$DEMOPW"
  umask 077
  printf 'Kanakku live site: https://%s\nAdmin:       admin@kanakku.local / %s\nSample user: demo@kanakku.local / %s  (or press "Open the demo shop")\n' "$DOMAIN" "$ADMINPW" "$DEMOPW" > /root/kanakku-admin.txt
  chmod 600 /root/kanakku-admin.txt
  echo "    Created .env. Logins saved in /root/kanakku-admin.txt"
fi
set_kv APP_ENV production; set_kv APP_URL "https://$DOMAIN"; set_kv KANAKKU_LLM openai
if ! grep -q "^OPENAI_API_KEY=.\+" .env; then
  if [ -r /dev/tty ]; then
    printf '    Paste your OPENAI_API_KEY (hidden) and press Enter: '; read -rs V </dev/tty; echo
    [ -n "$V" ] && set_kv OPENAI_API_KEY "$V"
  fi
  grep -q "^OPENAI_API_KEY=.\+" .env || echo "    OPENAI_API_KEY is empty: the site runs, AI answers start once you run  bash $APP/deploy/vps/set-key.sh"
fi
chmod 600 .env

step "3/6  Building the Kanakku image (first time takes 3-6 minutes)"
docker build -q -t $NAME:latest . >/dev/null
UID_IN=$(docker run --rm --entrypoint id $NAME:latest -u); chown -R "$UID_IN" "$APP/data"
echo "    Image built."

step "4/6  Finding Traefik (it gives the free HTTPS certificate)"
TRAEFIK="$(docker ps --format '{{.Names}} {{.Image}}' | awk 'tolower($2) ~ /traefik/ {print $1; exit}')"
[ -z "$TRAEFIK" ] && { echo "No running Traefik container found on this server."; exit 1; }
ARGS="$(docker inspect -f '{{join .Config.Cmd "\n"}}{{"\n"}}{{join .Args "\n"}}' "$TRAEFIK" 2>/dev/null || true)"
LABELS="$(docker ps -q | while read -r id; do n="$(docker inspect -f '{{.Name}}' "$id")"; [ "$n" = "/$NAME" ] && continue
  docker inspect -f '{{range $k,$v := .Config.Labels}}{{$k}}={{$v}}{{"\n"}}{{end}}' "$id"; done | grep '^traefik\.' || true)"
RESOLVER="$(printf '%s\n' "$LABELS" | sed -n 's/.*\.tls\.certresolver=//p' | head -1)"
[ -z "$RESOLVER" ] && RESOLVER="$(printf '%s\n' "$ARGS" | sed -n 's/^--certificatesresolvers\.\([^.]*\)\..*/\1/p' | head -1)"
EP_SECURE="$(printf '%s\n' "$ARGS" | sed -n 's/^--entrypoints\.\([^.]*\)\.address=:443$/\1/p' | head -1)"; EP_SECURE="${EP_SECURE:-websecure}"
EP_WEB="$(printf '%s\n' "$ARGS" | sed -n 's/^--entrypoints\.\([^.]*\)\.address=:80$/\1/p' | head -1)"; EP_WEB="${EP_WEB:-web}"
NETWORK="$(docker inspect -f '{{range $k,$v := .NetworkSettings.Networks}}{{$k}}{{"\n"}}{{end}}' "$TRAEFIK" | grep -v '^$' | grep -vx bridge | head -1)"
NETWORK="${NETWORK:-bridge}"; [ "$NETWORK" = host ] && NETWORK=bridge
echo "    Traefik: $TRAEFIK · network $NETWORK · https entrypoint $EP_SECURE · certificate ${RESOLVER:-default}"

step "5/6  Starting Kanakku on https://$DOMAIN"
docker rm -f $NAME >/dev/null 2>&1 || true
PORT=8020; while ss -tlnH "( sport = :$PORT )" 2>/dev/null | grep -q LISTEN; do PORT=$((PORT + 1)); done
TLS=(--label "traefik.http.routers.$NAME.tls=true")
[ -n "$RESOLVER" ] && TLS+=(--label "traefik.http.routers.$NAME.tls.certresolver=$RESOLVER")
docker run -d --name $NAME --restart unless-stopped --network "$NETWORK" \
  -p 127.0.0.1:$PORT:8000 -e TZ=Asia/Kolkata --env-file .env -v "$APP/data:/data" \
  --label "traefik.enable=true" --label "traefik.docker.network=$NETWORK" \
  --label "traefik.http.services.$NAME.loadbalancer.server.port=8000" \
  --label "traefik.http.routers.$NAME.rule=Host(\`$DOMAIN\`)" \
  --label "traefik.http.routers.$NAME.entrypoints=$EP_SECURE" "${TLS[@]}" \
  --label "traefik.http.routers.$NAME-http.rule=Host(\`$DOMAIN\`)" \
  --label "traefik.http.routers.$NAME-http.entrypoints=$EP_WEB" \
  --label "traefik.http.routers.$NAME-http.middlewares=$NAME-https" \
  --label "traefik.http.middlewares.$NAME-https.redirectscheme.scheme=https" \
  $NAME:latest >/dev/null

step "6/6  Checking it works"
ok=""; for _ in $(seq 1 40); do sleep 2; curl -s --max-time 3 http://127.0.0.1:$PORT/healthz >/dev/null && { ok=1; break; }; done
[ -z "$ok" ] && { echo "Kanakku did not start. Last log lines:"; docker logs --tail 40 $NAME; exit 1; }
CODE=000; for _ in $(seq 1 30); do
  CODE="$(curl -s -o /dev/null -w '%{http_code}' --max-time 6 --resolve "$DOMAIN:443:127.0.0.1" "https://$DOMAIN/healthz" || true)"
  [ "$CODE" = 200 ] && break; sleep 3; done
# daily database backup at 03:00 India time (keeps 30)
cat > /etc/cron.d/kanakku-backup <<CRON
30 21 * * * root mkdir -p $APP/backups && docker exec $NAME python -c "import sqlite3;sqlite3.connect('/data/kanakku.db').backup(sqlite3.connect('/data/backup-\$(date +\%F).db'))" && find $APP/data -name 'backup-*.db' -mtime +30 -delete
CRON
chmod 644 /etc/cron.d/kanakku-backup
docker image prune -f >/dev/null
echo
echo "============================================================"
if [ "$CODE" = 200 ]; then echo "  DONE - Kanakku is live with HTTPS:  https://$DOMAIN"
else echo "  Kanakku is running. HTTPS answered $CODE: wait 1-2 minutes for DNS + certificate, then open https://$DOMAIN"; fi
echo "  Logins: cat /root/kanakku-admin.txt"
echo "  Logs:   docker logs -f $NAME      Update: run the same install command again"
echo "============================================================"
