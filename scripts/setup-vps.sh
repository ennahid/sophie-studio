#!/usr/bin/env bash
# One-time server setup. Run as root on a fresh Ubuntu/Debian VPS:
#   git clone https://github.com/ennahid/sophie-studio /opt/sophie && cd /opt/sophie
#   DOMAIN=yourdomain.com ADMIN_EMAIL=you@example.com bash scripts/setup-vps.sh
# Safe to re-run: it never overwrites an existing .env value.
set -euo pipefail
cd "$(dirname "$0")/.."

: "${DOMAIN:?Set DOMAIN=yourdomain.com}"
: "${ADMIN_EMAIL:?Set ADMIN_EMAIL=you@example.com}"

echo "==> Packages"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq ca-certificates curl git ufw openssl cron >/dev/null
if ! command -v docker >/dev/null; then
  curl -fsSL https://get.docker.com | sh
fi

echo "==> Firewall (SSH, HTTP, HTTPS only)"
ufw allow OpenSSH >/dev/null
ufw allow 80/tcp >/dev/null
ufw allow 443/tcp >/dev/null
ufw allow 443/udp >/dev/null
ufw --force enable >/dev/null

echo "==> Swap (helps small VPS plans)"
if ! swapon --show | grep -q .; then
  fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile >/dev/null && swapon /swapfile
  echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

echo "==> .env"
[ -f .env ] || cp .env.example .env
chmod 600 .env
set_env() {  # set_env KEY VALUE  (only if the key is empty)
  local key="$1" val="$2"
  if grep -qE "^${key}=$" .env; then
    sed -i "s|^${key}=$|${key}=${val//|/\\|}|" .env
  fi
}
force_env() { sed -i "s|^$1=.*|$1=${2//|/\\|}|" .env; }
gen() { openssl rand -base64 33 | tr -dc 'A-Za-z0-9' | head -c 32; }
grep -qE "^DOMAIN=example.com$" .env && force_env DOMAIN "$DOMAIN"
grep -qE "^ADMIN_EMAIL=you@example.com$" .env && force_env ADMIN_EMAIL "$ADMIN_EMAIL"
grep -qE "^WP_URL=https://example.com$" .env && force_env WP_URL "https://$DOMAIN"
set_env DB_PASSWORD "$(gen)"
set_env DB_ROOT_PASSWORD "$(gen)"
set_env ADMIN_PASSWORD "$(gen)"

echo "==> Start WordPress"
docker compose up -d
docker compose build pipeline

echo "==> Configure WordPress"
bash scripts/wp-init.sh

echo "==> Nightly backups + pipeline schedule"
cat > /etc/cron.d/sophie <<CRON
SHELL=/bin/bash
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
# 03:15 server time: database + uploads backup (keeps 14 days)
15 3 * * * root cd $(pwd) && bash scripts/backup.sh >> /var/log/sophie-backup.log 2>&1
# 05:00: draft the next 3 queued topics and send them to WordPress as Pending Review
0 5 * * * root cd $(pwd) && docker compose run --rm -T pipeline sophie run --next 3 >> /var/log/sophie-pipeline.log 2>&1
# 05:30: make pins for anything you published since the last run
30 5 * * * root cd $(pwd) && docker compose run --rm -T pipeline sophie pins >> /var/log/sophie-pipeline.log 2>&1
# Mondays 06:00: check affiliate links in published posts
0 6 * * 1 root cd $(pwd) && docker compose run --rm -T pipeline sophie check-links >> /var/log/sophie-pipeline.log 2>&1
CRON
echo
echo "Done. Admin: https://$DOMAIN/wp-admin  user: $(grep ^ADMIN_USER= .env | cut -d= -f2)"
echo "Admin password is ADMIN_PASSWORD in $(pwd)/.env (change it after first login)."
