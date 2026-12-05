#!/usr/bin/env bash
# Adds or changes the OpenAI key on the live server and restarts Kanakku. The key is typed hidden and stays on the server.
set -euo pipefail
APP=/opt/kanakku
printf 'Paste your OPENAI_API_KEY (hidden) and press Enter: '; read -rs V; echo
[ -z "$V" ] && { echo "Nothing pasted. No change."; exit 1; }
if grep -q "^OPENAI_API_KEY=" "$APP/.env"; then sed -i "s|^OPENAI_API_KEY=.*|OPENAI_API_KEY=$V|" "$APP/.env"; else echo "OPENAI_API_KEY=$V" >> "$APP/.env"; fi
chmod 600 "$APP/.env"
cd "$APP" && bash deploy/vps/install.sh >/dev/null 2>&1 || docker restart kanakku >/dev/null
echo "Saved. Kanakku restarted with your key."
