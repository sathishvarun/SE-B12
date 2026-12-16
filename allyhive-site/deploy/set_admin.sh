#!/usr/bin/env bash
# Set (or change) the admin login on the server. Run it in Hostinger's browser terminal:
#     bash /root/allyhive-site/deploy/set_admin.sh
# You type the password (it isn't shown); a new 6-digit-code key is made for your authenticator app.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
[ -f .env ] || { echo "No .env yet: deploy the site first."; exit 1; }
read -rp "Admin username [sathish]: " U; U="${U:-sathish}"
while :; do
  read -rsp "New admin password (12+ characters, not shown): " P; echo
  [ ${#P} -ge 12 ] || { echo "Too short, try again."; continue; }
  read -rsp "Type it again: " P2; echo
  [ "$P" = "$P2" ] && break; echo "They don't match, try again."
done
OUT="$(ADMIN_PW="$P" python3 - <<'PY'
import os, sys
sys.path.insert(0, ".")
from api.hashpw import make
from api.security import new_totp_secret
print(make(os.environ["ADMIN_PW"])); print(new_totp_secret())
PY
)"
unset P P2
HASH="$(printf '%s\n' "$OUT" | sed -n 1p)"; TOTP="$(printf '%s\n' "$OUT" | sed -n 2p)"
python3 - "$U" "$HASH" "$TOTP" <<'PY'
import sys, re
u, h, t = sys.argv[1:]
s = open(".env").read()
for k, v in (("ADMIN_USER", u), ("ADMIN_PASSWORD_HASH", h), ("ADMIN_TOTP_SECRET", t)):
    s = re.sub(rf"^{k}=.*$", lambda m: f"{k}={v}", s, flags=re.M) if re.search(rf"^{k}=", s, flags=re.M) else s + f"\n{k}={v}\n"
open(".env", "w").write(s)
PY
echo
echo "Open Google Authenticator (or Microsoft Authenticator) > + > Enter a setup key:"
echo "    Account: AllyHive admin      Key: $TOTP      (time based)"
echo
echo "Restarting the forms backend with the new login..."
docker rm -f allyhive-api >/dev/null 2>&1 || true
bash deploy/connect_domain_traefik.sh www.allyhive.in allyhive.in >/dev/null
echo "Done. Sign in at https://www.allyhive.in/admin/ with '$U', your password and the 6-digit code from the app."
