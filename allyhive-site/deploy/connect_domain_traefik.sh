#!/usr/bin/env bash
# =============================================================================
#  Put the AllyHive website + forms backend on your domain through the Traefik that already
#  runs on your Hostinger VPS (same setup as Virundhu / Beldex). Free HTTPS included.
#
#  Run INSIDE the project folder on the VPS:
#      bash deploy/connect_domain_traefik.sh www.allyhive.in allyhive.in   (first = main address, others redirect to it)
#
#  Two containers:  allyhive-site (nginx: pages, Traefik talks to it)
#                   allyhive-api  (forms backend: only nginx can reach it; data in the allyhive-data volume)
#  Other apps on the server are NOT touched. Safe to run again after copying new code.
# =============================================================================
set -euo pipefail

[ $# -lt 1 ] && { echo "Usage: bash deploy/connect_domain_traefik.sh yourdomain.com [www.yourdomain.com]"; exit 1; }
DOMAINS=("$@")
APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
NAME=allyhive-site; API=allyhive-api; INTNET=allyhive-internal; VOL=allyhive-data
APP_PORT=8080
cd "$APP_DIR"
step() { echo; echo "==> $*"; }

# The first domain is the main address; any others (e.g. allyhive.in) redirect to it permanently.
RULE="Host(\`${DOMAINS[0]}\`)"
ALT=""; for d in "${DOMAINS[@]:1}"; do ALT="${ALT:+$ALT || }Host(\`$d\`)"; done
ALLRULE="$RULE${ALT:+ || $ALT}"

step "1/6  Finding Traefik"
TRAEFIK="$(docker ps --format '{{.Names}} {{.Image}}' | awk 'tolower($2) ~ /traefik/ {print $1; exit}' || true)"
[ -z "$TRAEFIK" ] && { echo "No running Traefik container found on this server."; exit 1; }
ARGS="$(docker inspect -f '{{join .Config.Cmd "\n"}}{{"\n"}}{{join .Args "\n"}}' "$TRAEFIK" 2>/dev/null || true)"
LABELS="$(docker ps -q | xargs -r docker inspect -f '{{range $k,$v := .Config.Labels}}{{$k}}={{$v}}{{"\n"}}{{end}}' | grep '^traefik\.' || true)"
RESOLVER="$(printf '%s\n' "$LABELS" | sed -n 's/.*\.tls\.certresolver=//p' | head -1 || true)"
[ -z "$RESOLVER" ] && RESOLVER="$(printf '%s\n' "$ARGS" | sed -n 's/^--certificatesresolvers\.\([^.]*\)\..*/\1/p' | head -1 || true)"
EP_SECURE="$(printf '%s\n' "$ARGS" | sed -n 's/^--entrypoints\.\([^.]*\)\.address=:443$/\1/p' | head -1 || true)"; EP_SECURE="${EP_SECURE:-websecure}"
EP_WEB="$(printf '%s\n' "$ARGS" | sed -n 's/^--entrypoints\.\([^.]*\)\.address=:80$/\1/p' | head -1 || true)"; EP_WEB="${EP_WEB:-web}"
NETWORK="$(docker inspect -f '{{range $k,$v := .NetworkSettings.Networks}}{{$k}}{{"\n"}}{{end}}' "$TRAEFIK" | grep -v '^$' | grep -vx bridge | head -1 || true)"
NETWORK="${NETWORK:-bridge}"; [ "$NETWORK" = host ] && NETWORK=bridge
echo "    Traefik: $TRAEFIK · network: $NETWORK · https entrypoint: $EP_SECURE · certificate: ${RESOLVER:-default}"

step "2/6  Checking settings (.env)"
[ -f dist/index.html ] || { echo "dist/ is missing: run python3 build.py on your Mac first."; exit 1; }
[ -f .env ] || { echo "No .env here. Copy .env.example to .env on your Mac, fill it in, and run update_live.sh again."; exit 1; }
chmod 600 .env
grep -q '^ADMIN_PASSWORD_HASH=pbkdf2' .env || echo "    Note: admin login not set yet (ADMIN_PASSWORD_HASH). Forms still work."
grep -q '^SMTP_PASSWORD=.\+' .env || echo "    Note: email alerts are off until SMTP_PASSWORD is set. Forms are still saved."
grep -q '^CALLMEBOT_APIKEY=.\+' .env || echo "    Note: WhatsApp alerts are off until CALLMEBOT_APIKEY is set."
grep -q '^ADMIN_TOTP_SECRET=.\+' .env || echo "    WARNING: two-step admin sign-in is OFF. Run: python3 -m api.totp_setup (on your Mac) and add the line to .env."
grep -q '^SECRET_KEY=change-me' .env && { echo "    STOP: SECRET_KEY in .env is still the example value. Set a long random one."; exit 1; } || true
grep -q '^BACKUP_PASSPHRASE=.\+' .env || echo "    Note: backups are not encrypted until BACKUP_PASSPHRASE is set."
docker network inspect "$INTNET" >/dev/null 2>&1 || docker network create "$INTNET" >/dev/null
docker volume inspect "$VOL" >/dev/null 2>&1 || docker volume create "$VOL" >/dev/null

step "3/6  Building the images"
docker build -q -t $API:latest -f api/Dockerfile . >/dev/null && echo "    Backend image built."
docker build -q -t $NAME:latest . >/dev/null && echo "    Website image built."

step "3b    AI model for Ask AllyHive (Ollama on this server, nothing leaves it)"
# Adds the model settings once (an existing .env keeps any choice you made). AI_PROVIDER=off turns this step off.
grep -q '^AI_PROVIDER=' .env || printf '\nAI_PROVIDER=ollama\nOLLAMA_URL=http://ollama:11434\nOLLAMA_MODEL=qwen2.5:3b\nOLLAMA_TIMEOUT=25\n' >> .env
if grep -q '^AI_PROVIDER=ollama' .env; then
  docker volume inspect allyhive-ollama >/dev/null 2>&1 || docker volume create allyhive-ollama >/dev/null
  if ! docker ps --format '{{.Names}}' | grep -qx allyhive-ollama; then
    docker rm -f allyhive-ollama >/dev/null 2>&1 || true
    # internal network only (no port on the internet); capped so the website and backend always have room
    docker run -d --name allyhive-ollama --restart unless-stopped --network "$INTNET" --network-alias ollama \
      -v allyhive-ollama:/root/.ollama --memory 5g --cpus 1.5 -e OLLAMA_KEEP_ALIVE=24h -e OLLAMA_NUM_PARALLEL=1 \
      --log-opt max-size=5m --log-opt max-file=2 ollama/ollama:latest >/dev/null
    sleep 3
  fi
  MODEL=$(grep '^OLLAMA_MODEL=' .env | cut -d= -f2-); MODEL=${MODEL:-qwen2.5:3b}
  docker exec allyhive-ollama ollama list 2>/dev/null | grep -q "^${MODEL}" || { echo "    Downloading ${MODEL} (about 2 GB, first time only)…"; docker exec allyhive-ollama ollama pull "$MODEL" >/dev/null; }
  echo "    AI model ready: ${MODEL}"
fi

step "4/6  Starting the forms backend"
docker rm -f $API >/dev/null 2>&1 || true
docker run -d --name $API --restart unless-stopped --network "$INTNET" --network-alias api \
  --env-file .env -e DATA_DIR=/data -e SITE_URL="https://${DOMAINS[0]}" -v "$VOL:/data" \
  --read-only --tmpfs /tmp --cap-drop ALL --security-opt no-new-privileges \
  --memory 384m --pids-limit 200 --cpus 1 \
  --log-opt max-size=5m --log-opt max-file=2 $API:latest >/dev/null
ok=""; for _ in $(seq 1 30); do sleep 1; docker exec $API python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/api/health',timeout=2)" 2>/dev/null && { ok=1; break; }; done
[ -z "$ok" ] && { echo "The backend did not start. Last log lines:"; docker logs --tail 40 $API; exit 1; }
echo "    Backend running."

step "5/6  Starting the website for ${DOMAINS[*]}"
docker rm -f $NAME >/dev/null 2>&1 || true
TLS=(--label "traefik.http.routers.$NAME.tls=true")
ALTL=()
if [ -n "$ALT" ]; then
  ALTL=(--label "traefik.http.routers.$NAME-alt.rule=$ALT" --label "traefik.http.routers.$NAME-alt.entrypoints=$EP_SECURE"
        --label "traefik.http.routers.$NAME-alt.tls=true" --label "traefik.http.routers.$NAME-alt.middlewares=$NAME-to-main"
        --label "traefik.http.middlewares.$NAME-to-main.redirectregex.regex=^https?://[^/]+/(.*)"
        --label "traefik.http.middlewares.$NAME-to-main.redirectregex.replacement=https://${DOMAINS[0]}/\${1}"
        --label "traefik.http.middlewares.$NAME-to-main.redirectregex.permanent=true")
  [ -n "$RESOLVER" ] && ALTL+=(--label "traefik.http.routers.$NAME-alt.tls.certresolver=$RESOLVER")
fi
[ -n "$RESOLVER" ] && TLS+=(--label "traefik.http.routers.$NAME.tls.certresolver=$RESOLVER")
docker create --name $NAME --restart unless-stopped --network "$NETWORK" \
  --read-only --tmpfs /tmp --cap-drop ALL --security-opt no-new-privileges --memory 128m --pids-limit 100 \
  --log-opt max-size=5m --log-opt max-file=2 \
  --label "traefik.enable=true" --label "traefik.docker.network=$NETWORK" \
  --label "traefik.http.services.$NAME.loadbalancer.server.port=$APP_PORT" \
  --label "traefik.http.routers.$NAME.rule=$RULE" --label "traefik.http.routers.$NAME.entrypoints=$EP_SECURE" "${TLS[@]}" \
  --label "traefik.http.routers.$NAME-http.rule=$ALLRULE" --label "traefik.http.routers.$NAME-http.entrypoints=$EP_WEB" \
  --label "traefik.http.routers.$NAME-http.middlewares=$NAME-https" \
  --label "traefik.http.middlewares.$NAME-https.redirectscheme.scheme=https" \
  "${ALTL[@]}" $NAME:latest >/dev/null
docker network connect "$INTNET" $NAME
docker start $NAME >/dev/null
echo "    Website started."

echo "    Nightly backup of enquiries: 2:15 am, kept 14 days in /root/allyhive-backups"
printf '15 2 * * * root bash %s/deploy/backup_leads.sh >> /var/log/allyhive-backup.log 2>&1\n' "$APP_DIR" > /etc/cron.d/allyhive-backup
chmod 644 /etc/cron.d/allyhive-backup

step "6/6  Checking it works"
ok=""; for _ in $(seq 1 30); do sleep 2; PAGE="$(docker exec $NAME wget -qO- http://127.0.0.1:$APP_PORT/ 2>/dev/null || true)"; case "$PAGE" in *AllyHive*) ok=1; break;; esac; done
[ -z "$ok" ] && { echo "The website did not start. Last log lines:"; docker logs --tail 40 $NAME; exit 1; }
case "$(docker exec $NAME wget -qO- http://127.0.0.1:$APP_PORT/api/health 2>/dev/null || true)" in *'"ok"'*) echo "    Forms reach the backend.";; *) echo "    WARNING: the website can't reach the backend.";; esac
CODE=000; for _ in $(seq 1 20); do CODE="$(curl -sk -o /dev/null -w '%{http_code}' --max-time 5 --resolve "${DOMAINS[0]}:443:127.0.0.1" "https://${DOMAINS[0]}/" || true)"; [ "$CODE" = 200 ] && break; sleep 3; done
echo
echo "============================================================"
[ "$CODE" = 200 ] && echo "  DONE - live at https://${DOMAINS[0]}   ·   enquiries: https://${DOMAINS[0]}/admin/" \
                  || echo "  Running, but HTTPS isn't answering yet (HTTP $CODE). Check DNS A records point to this server, wait 2 minutes, retry."
echo "  Logs:     docker logs -f $NAME   ·   docker logs -f $API"
echo "  Backup:   docker run --rm -v $VOL:/d -v \$PWD:/b alpine cp /d/leads.db /b/leads-backup.db"
echo "============================================================"
