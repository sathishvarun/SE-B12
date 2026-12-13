#!/usr/bin/env bash
# Put SK Mini Mart CRM online with HTTPS on your VPS (Ubuntu 22.04/24.04).
#   bash deploy/go_live.sh crm.sathishsakthivel.tech
# Safe to run again after copying new code: it rebuilds and restarts only this app. Other apps are not touched.
set -euo pipefail
DOMAIN="${1:-}"
[ -z "$DOMAIN" ] && { echo "Usage: bash deploy/go_live.sh crm.yourdomain.com"; exit 1; }
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"
step() { echo; echo "==> $*"; }
rand() { head -c 48 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c "${1:-32}"; }
port_busy() { ss -tlnH "( sport = :$1 )" 2>/dev/null | grep -q LISTEN; }

step "1/6  Docker"
if ! command -v docker >/dev/null 2>&1; then
  echo "    Installing Docker (2-3 minutes)…"
  curl -fsSL https://get.docker.com | sh >/dev/null
fi
docker compose version >/dev/null 2>&1 || { echo "Docker Compose is missing. Run: apt-get install -y docker-compose-plugin"; exit 1; }
echo "    $(docker --version)"

step "2/6  Settings (.env.live, kept only on this server)"
if [ ! -f .env.live ]; then
  read -rp "    CEO email [owner@skminimart.com]: " OWNER_EMAIL; OWNER_EMAIL="${OWNER_EMAIL:-owner@skminimart.com}"
  while :; do
    read -rsp "    Choose the CEO password (min 12 characters): " P1; echo
    read -rsp "    Type it again: " P2; echo
    [ "$P1" = "$P2" ] && [ ${#P1} -ge 12 ] && break
    echo "    They don't match or it's too short. Try again."
  done
  read -rp "    Load the sample company so friends can try every screen? [Y/n]: " DEMO
  case "${DEMO:-Y}" in [Nn]*) SEED=false ;; *) SEED=true ;; esac
  umask 077
  cat > .env.live <<ENV
APP_NAME=SK Mini Mart CRM
BASE_URL=https://$DOMAIN
COOKIE_SECURE=true
SECRET_KEY=$(rand 64)
OWNER_NAME=Sathish
OWNER_EMAIL=$OWNER_EMAIL
OWNER_PASSWORD=$P1
SEED_DEMO=$SEED
AI_ENABLED=false
# Mail (Google Workspace SMTP relay or an app password). Leave empty and mails are kept in the app's outbox.
SMTP_HOST=
SMTP_PORT=587
SMTP_USER=
SMTP_PASSWORD=
MAIL_FROM=
ENV
  { echo "POSTGRES_PASSWORD=$(rand 32)"; echo "APP_DB_PASSWORD=$(rand 32)"; } > .db.secrets
  chmod 600 .env.live .db.secrets
  echo "    Saved. (Passwords stay on this server only.)"
else
  sed -i "s#^BASE_URL=.*#BASE_URL=https://$DOMAIN#" .env.live
  echo "    Using the existing .env.live"
fi
set -a; . ./.db.secrets; set +a
export DOMAIN

step "3/6  HTTPS: Traefik or Caddy"
TRAEFIK="$(docker ps --format '{{.Names}} {{.Image}}' | awk 'tolower($2) ~ /traefik/ {print $1; exit}')"
FILES=(-f docker-compose.live.yml)
if [ -n "$TRAEFIK" ]; then
  ARGS="$(docker inspect -f '{{join .Config.Cmd "\n"}}{{"\n"}}{{join .Args "\n"}}' "$TRAEFIK" 2>/dev/null || true)"
  LABELS="$(docker ps -q | xargs -r docker inspect -f '{{range $k,$v := .Config.Labels}}{{$k}}={{$v}}{{"\n"}}{{end}}' | grep '^traefik\.' || true)"
  CERT_RESOLVER="$(printf '%s\n' "$LABELS" | sed -n 's/.*\.tls\.certresolver=//p' | head -1)"
  [ -z "$CERT_RESOLVER" ] && CERT_RESOLVER="$(printf '%s\n' "$ARGS" | sed -n 's/^--certificatesresolvers\.\([^.]*\)\..*/\1/p' | head -1)"
  EP_SECURE="$(printf '%s\n' "$ARGS" | sed -n 's/^--entrypoints\.\([^.]*\)\.address=:443$/\1/p' | head -1)"; EP_SECURE="${EP_SECURE:-websecure}"
  EP_WEB="$(printf '%s\n' "$ARGS" | sed -n 's/^--entrypoints\.\([^.]*\)\.address=:80$/\1/p' | head -1)"; EP_WEB="${EP_WEB:-web}"
  TRAEFIK_NETWORK="$(docker inspect -f '{{range $k,$v := .NetworkSettings.Networks}}{{$k}}{{"\n"}}{{end}}' "$TRAEFIK" | grep -v '^$' | grep -vxE 'bridge|host' | head -1)"
  [ -z "$TRAEFIK_NETWORK" ] && { echo "    Traefik has no Docker network to join. Ask for help."; exit 1; }
  export CERT_RESOLVER EP_SECURE EP_WEB TRAEFIK_NETWORK
  FILES+=(-f docker-compose.traefik.yml)
  echo "    Traefik found ($TRAEFIK): network $TRAEFIK_NETWORK, HTTPS entrypoint $EP_SECURE, certificates ${CERT_RESOLVER:-default}"
else
  if port_busy 80 || port_busy 443; then
    echo "    Ports 80/443 are used by another program (not Traefik). Stop it or ask for help; nothing was changed."; exit 1
  fi
  printf '%s {\n  encode gzip\n  reverse_proxy app:8000\n  header Strict-Transport-Security "max-age=31536000; includeSubDomains"\n}\n' "$DOMAIN" > Caddyfile
  FILES+=(-f docker-compose.caddy.yml)
  echo "    No Traefik: Caddy will serve https://$DOMAIN and renew the certificate by itself."
fi
export APP_PORT=8600; while port_busy "$APP_PORT" && ! docker ps --format '{{.Names}}' | grep -q '^skcrm-app'; do APP_PORT=$((APP_PORT + 1)); done

step "4/6  Firewall"
if command -v ufw >/dev/null && ufw status | grep -q "Status: active"; then ufw allow 80/tcp >/dev/null; ufw allow 443/tcp >/dev/null; echo "    Opened 80 and 443."; else echo "    Firewall is off or not ufw: nothing to change."; fi

step "5/6  Building and starting (first time 3-5 minutes)"
docker compose "${FILES[@]}" up -d --build
echo "    Waiting for the app…"
ok=0
for i in $(seq 1 60); do
  if curl -fs "http://127.0.0.1:$APP_PORT/healthz" >/dev/null 2>&1; then ok=1; break; fi
  sleep 3
done
[ $ok = 1 ] || { echo "    The app did not start. Last lines:"; docker compose "${FILES[@]}" logs --tail 40 app; exit 1; }
# The first CEO password is only needed once; take it out of the settings file now that the account exists.
sed -i 's/^OWNER_PASSWORD=.*/OWNER_PASSWORD=/' .env.live

step "6/6  Checking HTTPS"
code=""
for i in $(seq 1 20); do
  code="$(curl -s -o /dev/null -w '%{http_code}' --max-time 8 "https://$DOMAIN/healthz" || true)"
  [ "$code" = 200 ] && break; sleep 6
done
echo
if [ "$code" = 200 ]; then
  echo "  Live: https://$DOMAIN   (padlock on, HTTP goes to HTTPS automatically)"
else
  echo "  The app runs, but https://$DOMAIN is not answering yet (code: ${code:-none})."
  echo "  Check the DNS A record for $DOMAIN points to this server: $(curl -s --max-time 5 https://api.ipify.org || echo 'this server IP')"
  echo "  DNS can take up to 30 minutes. Then run this script again."
fi
echo "  Sign in with the CEO email and the password you chose."
[ -f .env.live ] && grep -q '^SEED_DEMO=true' .env.live && echo "  Sample team logins: docker exec skcrm-app-1 cat /app/data/demo-logins.txt"
echo "  Update later: copy the new code, then run this script again."
