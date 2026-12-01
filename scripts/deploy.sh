#!/usr/bin/env bash
# Pull the latest code and restart. Run on the server from the repo folder.
set -euo pipefail
cd "$(dirname "$0")/.."
git pull --ff-only
docker compose up -d
docker compose build pipeline
echo "deployed $(git rev-parse --short HEAD)"
