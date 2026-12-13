#!/usr/bin/env bash
# =============================================================================
#  Put the portfolio on your domain through the Traefik that already runs on
#  your Hostinger VPS (same setup as Virundhu / Beldex). Free HTTPS included.
#
#  Run INSIDE the project folder on the VPS:
#      bash deploy/connect_domain_traefik.sh sathishsakthivel.tech www.sathishsakthivel.tech
#
#  Other apps on the server are NOT touched. Safe to run again after copying new code.
# =============================================================================
set -euo pipefail

[ $# -lt 1 ] && { echo "Usage: bash deploy/connect_domain_traefik.sh yourdomain.com [www.yourdomain.com]"; exit 1; }
DOMAINS=("$@")
APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
NAME=sathish-portfolio
APP_PORT=8080
cd "$APP_DIR"
step() { echo; echo "==> $*"; }

RULE=""; for d in "${DOMAINS[@]}"; do RULE="${RULE:+$RULE || }Host(\`$d\`)"; done

step "1/5  Finding Traefik"
TRAEFIK="$(docker ps --format '{{.Names}} {{.Image}}' | awk 'tolower($2) ~ /traefik/ {print $1; exit}')"
[ -z "$TRAEFIK" ] && { echo "No running Traefik container found on this server."; exit 1; }
ARGS="$(docker inspect -f '{{join .Config.Cmd "\n"}}{{"\n"}}{{join .Args "\n"}}' "$TRAEFIK" 2>/dev/null || true)"
LABELS="$(docker ps -q | xargs -r docker inspect -f '{{range $k,$v := .Config.Labels}}{{$k}}={{$v}}{{"\n"}}{{end}}' | grep '^traefik\.' || true)"
RESOLVER="$(printf '%s\n' "$LABELS" | sed -n 's/.*\.tls\.certresolver=//p' | head -1)"
[ -z "$RESOLVER" ] && RESOLVER="$(printf '%s\n' "$ARGS" | sed -n 's/^--certificatesresolvers\.\([^.]*\)\..*/\1/p' | head -1)"
EP_SECURE="$(printf '%s\n' "$ARGS" | sed -n 's/^--entrypoints\.\([^.]*\)\.address=:443$/\1/p' | head -1)"; EP_SECURE="${EP_SECURE:-websecure}"
EP_WEB="$(printf '%s\n' "$ARGS" | sed -n 's/^--entrypoints\.\([^.]*\)\.address=:80$/\1/p' | head -1)"; EP_WEB="${EP_WEB:-web}"
NETWORK="$(docker inspect -f '{{range $k,$v := .NetworkSettings.Networks}}{{$k}}{{"\n"}}{{end}}' "$TRAEFIK" | grep -v '^$' | grep -vx bridge | head -1)"
NETWORK="${NETWORK:-bridge}"; [ "$NETWORK" = host ] && NETWORK=bridge
echo "    Traefik: $TRAEFIK · network: $NETWORK · https entrypoint: $EP_SECURE · certificate: ${RESOLVER:-default}"

step "2/5  Nothing to configure (static page)"

[ -f dist/index.html ] || python3 build.py
step "3/5  Building the image"
docker build -q -t $NAME:latest . >/dev/null && echo "    Image built."

step "4/5  Starting the container for ${DOMAINS[*]}"
docker rm -f $NAME >/dev/null 2>&1 || true
TLS=(--label "traefik.http.routers.$NAME.tls=true")
[ -n "$RESOLVER" ] && TLS+=(--label "traefik.http.routers.$NAME.tls.certresolver=$RESOLVER")
docker run -d --name $NAME --restart unless-stopped --network "$NETWORK" \
  -p "127.0.0.1:8600:$APP_PORT" \
  --label "traefik.enable=true" --label "traefik.docker.network=$NETWORK" \
  --label "traefik.http.services.$NAME.loadbalancer.server.port=$APP_PORT" \
  --label "traefik.http.routers.$NAME.rule=$RULE" --label "traefik.http.routers.$NAME.entrypoints=$EP_SECURE" "${TLS[@]}" \
  --label "traefik.http.routers.$NAME-http.rule=$RULE" --label "traefik.http.routers.$NAME-http.entrypoints=$EP_WEB" \
  --label "traefik.http.routers.$NAME-http.middlewares=$NAME-https" \
  --label "traefik.http.middlewares.$NAME-https.redirectscheme.scheme=https" \
  $NAME:latest >/dev/null
echo "    Container started."

step "5/5  Checking it works"
ok=""; for _ in $(seq 1 30); do sleep 2; curl -s --max-time 3 http://127.0.0.1:8600/ | grep -q "Sathish" && { ok=1; break; }; done
[ -z "$ok" ] && { echo "The app did not start. Last log lines:"; docker logs --tail 40 $NAME; exit 1; }
CODE=000; for _ in $(seq 1 20); do CODE="$(curl -sk -o /dev/null -w '%{http_code}' --max-time 5 --resolve "${DOMAINS[0]}:443:127.0.0.1" "https://${DOMAINS[0]}/" || true)"; [ "$CODE" = 200 ] && break; sleep 3; done
echo
echo "============================================================"
[ "$CODE" = 200 ] && echo "  DONE - live at https://${DOMAINS[0]} " \
                  || echo "  Running, but HTTPS isn't answering yet (HTTP $CODE). Check DNS A records point to this server, wait 2 minutes, retry."
echo "  Logs:     docker logs -f $NAME"
echo "  Update:   bash deploy/connect_domain_traefik.sh ${DOMAINS[*]}"
echo "============================================================"
