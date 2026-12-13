#!/usr/bin/env bash
# One command: rebuild, copy to the VPS, restart the site, and check the live page matches.
#   Run on your Mac, inside the project folder:   bash deploy/update_live.sh
# It asks for your VPS password (or uses your SSH key). Nothing is pushed to GitHub.
set -euo pipefail
HOST="root@187.127.153.245"
DIRV="/root/sathish-portfolio"
DOMAINS="sathishsakthivel.tech www.sathishsakthivel.tech"
cd "$(dirname "${BASH_SOURCE[0]}")/.."

echo "==> 1/4  Building"
python3 build.py

echo "==> 2/4  Copying to the VPS"
scp -r dist src nginx.conf Dockerfile deploy "$HOST:$DIRV/"

echo "==> 3/4  Restarting the site on the VPS"
ssh "$HOST" "chmod -R a+rX $DIRV && cd $DIRV && bash deploy/connect_domain_traefik.sh $DOMAINS"

echo "==> 4/4  Checking the live page"
sleep 4
LOCAL=$(md5 -q dist/index.html 2>/dev/null || md5sum dist/index.html | cut -d' ' -f1)
LIVE=$(curl -fsSL "https://sathishsakthivel.tech/?v=$(date +%s)" | { md5 -q 2>/dev/null || md5sum | cut -d' ' -f1; })
if [ "$LOCAL" = "$LIVE" ]; then echo "LIVE IS UP TO DATE  ($LOCAL)"; else echo "Live differs from local. Local $LOCAL, live $LIVE. Wait a minute and run: curl -sI https://sathishsakthivel.tech"; exit 1; fi
