#!/usr/bin/env bash
# Add or change keys on the server. Secrets are hidden while you paste. Enter keeps the saved value.
#   bash /opt/dealora/deploy/set-keys.sh
set -e
cd /opt/dealora
put() { python3 - "$1" "$2" <<'PY'
import sys, pathlib
k, v = sys.argv[1], sys.argv[2]; p = pathlib.Path(".env")
lines = [l for l in p.read_text().splitlines() if not l.startswith(k + "=")] + [f"{k}={v}"]
p.write_text("\n".join(lines) + "\n")
PY
}
ask() { local v; if [ "$3" = 1 ]; then read -r -s -p "$2: " v </dev/tty; echo; else read -r -p "$2: " v </dev/tty; fi; [ -n "$v" ] && put "$1" "$v"; return 0; }
ask COMPANY_NAME         "Company name (Enter to keep)" 0
ask ADMIN_EMAIL          "Admin email (Enter to keep)" 0
ask GOOGLE_CLIENT_ID     "Google OAuth Client ID" 0
ask GOOGLE_CLIENT_SECRET "Google OAuth Client secret" 1
ask ANTHROPIC_API_KEY    "Anthropic API key" 1
ask WHATSAPP_PHONE_ID    "WhatsApp phone number ID" 0
ask WHATSAPP_TOKEN       "WhatsApp access token" 1
ask TELEGRAM_BOT_TOKEN   "Telegram bot token" 1
chmod 600 .env
cd deploy && docker compose up -d --force-recreate app >/dev/null 2>&1
echo "Saved and restarted."
