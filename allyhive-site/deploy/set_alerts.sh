#!/usr/bin/env bash
# Turn on (or change) the alerts for new enquiries. Run it in Hostinger's browser terminal:
#     bash /root/allyhive-site/deploy/set_alerts.sh
# Keys are typed here only (not shown, never sent anywhere else), saved in the server's private .env,
# then the forms backend restarts and a test alert is sent.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
[ -f .env ] || { echo "No .env yet: deploy the site first."; exit 1; }
setenv() {  # setenv KEY VALUE ... : update or add lines in .env without showing the values
  python3 - "$@" <<'PY'
import re, sys
a = sys.argv[1:]; s = open(".env").read()
for k, v in zip(a[0::2], a[1::2]):
    if re.search(rf"^{k}=", s, flags=re.M):
        s = re.sub(rf"^{k}=.*$", lambda m: f"{k}={v}", s, flags=re.M)
    else:
        s = s.rstrip("\n") + f"\n{k}={v}\n"
open(".env", "w").write(s)
PY
}
echo "What do you want to set up?"
echo "  1) WhatsApp alerts (CallMeBot)"
echo "  2) Email (thank-you emails + email alerts) from your Hostinger mailbox"
read -rp "Type 1 or 2: " CHOICE
case "$CHOICE" in
  1)
    read -rp "Your WhatsApp number with country code, digits only [919500130111]: " PH; PH="${PH:-919500130111}"
    read -rsp "CallMeBot API key (not shown): " KEY; echo
    [ -n "$KEY" ] || { echo "No key typed. Nothing changed."; exit 1; }
    setenv CALLMEBOT_PHONE "$PH" CALLMEBOT_APIKEY "$KEY"; unset KEY ;;
  2)
    read -rp "Mailbox address [sathish@allyhive.in]: " U; U="${U:-sathish@allyhive.in}"
    read -rsp "Mailbox password (not shown): " P; echo
    [ -n "$P" ] || { echo "No password typed. Nothing changed."; exit 1; }
    read -rp "Send website emails from [info@allyhive.in]: " FROM; FROM="${FROM:-info@allyhive.in}"
    read -rp "Send new-enquiry alerts to [$U]: " TO; TO="${TO:-$U}"
    setenv SMTP_HOST smtp.hostinger.com SMTP_PORT 465 SMTP_USER "$U" SMTP_PASSWORD "$P" MAIL_FROM "AllyHive <$FROM>" NOTIFY_EMAIL "$TO" SEND_CONFIRMATION 1; unset P ;;
  *) echo "Nothing changed."; exit 1 ;;
esac
chmod 600 .env
echo "Saved. Restarting the forms backend..."
docker rm -f allyhive-api >/dev/null 2>&1 || true
bash deploy/connect_domain_traefik.sh www.allyhive.in allyhive.in >/dev/null
echo "Sending a test..."
if [ "$CHOICE" = 1 ]; then
  docker exec allyhive-api python -c "
import os, urllib.parse, urllib.request
u = 'https://api.callmebot.com/whatsapp.php?' + urllib.parse.urlencode({'phone': os.environ['CALLMEBOT_PHONE'], 'apikey': os.environ['CALLMEBOT_APIKEY'], 'text': 'AllyHive: WhatsApp alerts are ON. New enquiries from www.allyhive.in will arrive here.'})
r = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'AllyHive'}), timeout=25); b = r.read(400).decode('utf-8', 'replace').lower()
print('Test WhatsApp sent. Check your phone.' if r.status == 200 and 'error' not in b else 'CallMeBot did not accept it: check the number and key, then run this again.')
" || echo "Could not reach CallMeBot. Check the key and run this again."
else
  docker exec allyhive-api python -c "
import os
from api import notify
ok = notify._smtp_send(os.environ.get('NOTIFY_EMAIL') or os.environ['SMTP_USER'], 'AllyHive: email is working', '<p>Website emails from www.allyhive.in are working.</p>', 'Website emails from www.allyhive.in are working.')
print('Test email sent. Check your inbox.' if ok else 'Email not sent.')
" || echo "Email login failed: check the mailbox address and password, then run this again."
fi
echo "Done."
