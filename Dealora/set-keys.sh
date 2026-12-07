#!/usr/bin/env bash
# Saves logins and API keys into .env (never committed). Secret answers are hidden while you paste.
# Press Enter to keep what is already saved.
set -e
cd "$(dirname "$0")"
touch .env && chmod 600 .env

get() { grep -E "^$1=" .env | head -1 | cut -d= -f2-; }
put() {
  python3 - "$1" "$2" <<'PY'
import sys, pathlib
k, v = sys.argv[1], sys.argv[2]
p = pathlib.Path(".env"); lines = p.read_text().splitlines() if p.exists() else []
lines = [l for l in lines if not l.startswith(k + "=")] + [f"{k}={v}"]
p.write_text("\n".join(lines) + "\n")
PY
}
ask() { # name, question, secret(1/0)
  local cur; cur=$(get "$1")
  local shown="not set"; [ -n "$cur" ] && shown=$([ "$3" = 1 ] && echo "saved" || echo "$cur")
  if [ "$3" = 1 ]; then read -r -s -p "$2 [$shown]: " v; echo; else read -r -p "$2 [$shown]: " v; fi
  [ -n "$v" ] && put "$1" "$v"
  return 0
}

[ -z "$(get SECRET_KEY)" ] && put SECRET_KEY "$(python3 -c 'import secrets;print(secrets.token_urlsafe(48))')"
[ -z "$(get PORT)" ] && put PORT 8640
[ -z "$(get BASE_URL)" ] && put BASE_URL "http://localhost:$(get PORT)"

echo "── Admin login (only you see this) ──"
ask COMPANY_NAME   "Company name" 0
ask ADMIN_NAME     "Admin full name" 0
ask ADMIN_EMAIL    "Admin email (use your Gmail to sign in with Google too)" 0
ask ADMIN_PASSWORD "Admin password (10+ characters)" 1
echo "── Google sign-in + Gmail (optional, Setup → Connections shows how) ──"
ask GOOGLE_CLIENT_ID     "Google OAuth Client ID" 0
ask GOOGLE_CLIENT_SECRET "Google OAuth Client secret" 1
echo "── Claude AI (optional) ──"
ask ANTHROPIC_API_KEY "Anthropic API key" 1
echo "── WhatsApp Business (optional) ──"
ask WHATSAPP_PHONE_ID "WhatsApp phone number ID" 0
ask WHATSAPP_TOKEN    "WhatsApp access token" 1
echo "── Telegram (optional) ──"
ask TELEGRAM_BOT_TOKEN "Telegram bot token" 1
echo
echo "Saved to .env. Restart with ./start.sh"
