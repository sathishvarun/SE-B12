#!/usr/bin/env bash
# One command from your Mac: build, copy the site + forms backend + .env to the VPS, (re)start, and check.
#   cd ~/Downloads/SE-B12/allyhive-site && bash deploy/update_live.sh
# Set your domain once below (DOMAIN). Asks for your VPS password unless you use an SSH key. Nothing is pushed to GitHub.
set -euo pipefail
HOST="root@187.127.153.245"
DIRV="/root/allyhive-site"
DOMAIN="allyhive.in"                    # <-- change if you buy a different domain
cd "$(dirname "${BASH_SOURCE[0]}")/.."

echo "==> 1/4  Building for https://$DOMAIN"
SITE="https://www.$DOMAIN" python3 build.py

echo "==> 2/4  Copying to the VPS"
ssh "$HOST" "mkdir -p $DIRV"
[ -f .env ] || { echo "Missing .env: run  cp .env.example .env  and fill it in first (see README)."; exit 1; }
scp -r dist api nginx.conf security-headers.conf security-headers-admin.conf Dockerfile deploy "$HOST:$DIRV/"
scp .env "$HOST:$DIRV/.env"            # your keys go over SSH only, never to GitHub

echo "==> 3/4  Starting the site on the VPS"
ssh "$HOST" "cd $DIRV && bash deploy/connect_domain_traefik.sh www.$DOMAIN $DOMAIN"

echo "==> 4/4  Checking the live page"
sleep 4
if curl -fsSL "https://www.$DOMAIN/?v=$(date +%s)" | grep -q "AllyHive"; then echo "LIVE: https://www.$DOMAIN"; else echo "Not answering yet. Check the domain's DNS A records point to 187.127.153.245, wait a few minutes and run again."; exit 1; fi
