#!/usr/bin/env bash
# Database dump + uploads archive into ./backups, keeping 14 days.
set -euo pipefail
cd "$(dirname "$0")/.."
# Load .env literally (values may contain spaces)
while IFS='=' read -r k v; do [[ $k =~ ^[A-Z_][A-Z0-9_]*$ ]] && export "$k=$v"; done < .env
mkdir -p backups
stamp=$(date +%Y%m%d-%H%M)
docker compose exec -T db mariadb-dump -u root -p"${DB_ROOT_PASSWORD}" --single-transaction "${DB_NAME}" | gzip > "backups/db-${stamp}.sql.gz"
docker compose exec -T wordpress tar -C /var/www/html/wp-content -czf - uploads > "backups/uploads-${stamp}.tar.gz"
find backups -type f -mtime +14 -delete
echo "backup ${stamp} ok"
