#!/usr/bin/env bash
# Kalam on the VPS: one command to install or update, with HTTPS through the Traefik that already runs there.
#   curl -fsSL https://raw.githubusercontent.com/sathishvarun/SE-B12/main/Kalam/deploy/vps/install.sh | bash
# First run: makes /opt/kalam/.env with fresh random secrets, asks for the Claude and SerpApi keys (typed,
# not shown), and saves the admin login in /root/kalam-admin.txt. Later runs: newest code, same data.
set -euo pipefail
DOMAIN="${DOMAIN:-kalam.sathishsakthivel.tech}"
NAME=kalam
SRC=/opt/kalam-src; APP=/opt/kalam
step() { echo; echo "==> $*"; }
command -v rsync >/dev/null && command -v git >/dev/null || { apt-get update -qq && apt-get install -y -qq rsync git >/dev/null; }

step "1/6  Getting the newest Kalam code"
if [ -d "$SRC/.git" ]; then git -C "$SRC" fetch -q --depth 1 origin main && git -C "$SRC" reset -q --hard origin/main; else
  git clone -q --depth 1 --filter=blob:none --sparse https://github.com/sathishvarun/SE-B12 "$SRC"
  git -C "$SRC" sparse-checkout set Kalam
fi
mkdir -p "$APP/data"
rsync -a --delete --exclude .env --exclude data "$SRC/Kalam/" "$APP/"
cd "$APP"

step "2/6  Settings (.env)"
rnd() { python3 -c "import secrets;print(secrets.token_urlsafe($1))"; }
set_kv() { if grep -q "^$1=" .env; then sed -i "s|^$1=.*|$1=$2|" .env; else echo "$1=$2" >> .env; fi; }
if [ ! -f .env ]; then
  cp .env.example .env
  ADMINPW="Kalam-$(rnd 12)"; DEMOPW="Demo-$(rnd 9)"
  set_kv SECRET_KEY "$(rnd 48)"
  set_kv ADMIN_EMAIL "admin@kalam.test"; set_kv ADMIN_PASSWORD "$ADMINPW"
  set_kv DEMO_USER_EMAIL "demo@kalam.test"; set_kv DEMO_USER_PASSWORD "$DEMOPW"
  umask 077
  printf 'Kalam live site: https://%s\nAdmin:       admin@kalam.test / %s\nSample user: demo@kalam.test / %s\n' "$DOMAIN" "$ADMINPW" "$DEMOPW" > /root/kalam-admin.txt
  chmod 600 /root/kalam-admin.txt
  echo "    Created .env. Logins saved in /root/kalam-admin.txt"
fi
set_kv BASE_URL "https://$DOMAIN"; set_kv COOKIE_SECURE true; set_kv TRUST_PROXY true
for K in ANTHROPIC_API_KEY SERPAPI_API_KEY; do
  if ! grep -q "^$K=.\+" .env; then
    if [ -r /dev/tty ]; then
      printf '    Paste your %s (hidden) and press Enter: ' "$K"; read -rs V </dev/tty; echo
      [ -n "$V" ] && set_kv "$K" "$V"
    fi
    grep -q "^$K=.\+" .env || echo "    $K is still empty: research won't run until you add it in $APP/.env and run this again."
  fi
done
chmod 600 .env

step "3/6  Building the Kalam image (first time takes 3-6 minutes)"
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

step "5/6  Starting Kalam on https://$DOMAIN"
docker rm -f $NAME >/dev/null 2>&1 || true
PORT=8010; while ss -tlnH "( sport = :$PORT )" 2>/dev/null | grep -q LISTEN; do PORT=$((PORT + 1)); done
TLS=(--label "traefik.http.routers.$NAME.tls=true")
[ -n "$RESOLVER" ] && TLS+=(--label "traefik.http.routers.$NAME.tls.certresolver=$RESOLVER")
docker run -d --name $NAME --restart unless-stopped --network "$NETWORK" \
  -p 127.0.0.1:$PORT:8000 -e TZ=Asia/Kolkata --env-file .env -v "$APP/data:/app/data" \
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
[ -z "$ok" ] && { echo "Kalam did not start. Last log lines:"; docker logs --tail 40 $NAME; exit 1; }
CODE=000; for _ in $(seq 1 30); do
  CODE="$(curl -s -o /dev/null -w '%{http_code}' --max-time 6 --resolve "$DOMAIN:443:127.0.0.1" "https://$DOMAIN/healthz" || true)"
  [ "$CODE" = 200 ] && break; sleep 3; done
# daily database backup at 03:00 India time
echo "30 21 * * * root docker exec $NAME python -m app.cli backup >/dev/null 2>&1" > /etc/cron.d/kalam-backup; chmod 644 /etc/cron.d/kalam-backup
docker image prune -f >/dev/null
echo
echo "============================================================"
if [ "$CODE" = 200 ]; then echo "  DONE - Kalam is live with HTTPS:  https://$DOMAIN"
else echo "  Kalam is running. HTTPS answered $CODE: wait 1-2 minutes for DNS + certificate, then open https://$DOMAIN"; fi
echo "  Logins: cat /root/kalam-admin.txt"
echo "  Logs:   docker logs -f $NAME      Update: run the same install command again"
echo "============================================================"
