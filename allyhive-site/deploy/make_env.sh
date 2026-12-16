#!/usr/bin/env bash
# First deploy only: create the private settings file (.env) ON THE SERVER with fresh random secrets.
# Nobody (not GitHub, not the deploy job, not chat) ever sees these values. Never overwrites an existing .env.
#   bash deploy/make_env.sh https://www.allyhive.in
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
[ -f .env ] && { echo "    .env already exists on the server: kept as it is."; exit 0; }
rnd() { head -c "$1" /dev/urandom | base64 | tr -d '/+=\n' | head -c "$2"; }
umask 077
sed -e "s#^SITE_URL=.*#SITE_URL=${1:-https://www.allyhive.in}#" \
    -e "s#^ADMIN_USER=.*#ADMIN_USER=sathish#" \
    -e "s#^SECRET_KEY=.*#SECRET_KEY=$(rnd 64 64)#" \
    -e "s#^IP_SALT=.*#IP_SALT=$(rnd 32 32)#" \
    -e "s#^BACKUP_PASSPHRASE=.*#BACKUP_PASSPHRASE=$(rnd 32 32)#" .env.example > .env
chmod 600 .env
echo "    Created .env on the server with fresh secrets. Admin login: run  bash deploy/set_admin.sh"
