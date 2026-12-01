#!/usr/bin/env bash
# Turn automatic publishing on or off.
#   bash scripts/set-auto-publish.sh on    # new posts go live as soon as they're written
#   bash scripts/set-auto-publish.sh off   # new posts wait in WordPress as Pending Review
set -euo pipefail
cd "$(dirname "$0")/.."
mode="${1:-}"
case "$mode" in
  on)  val=true;  cap=add ;;
  off) val=false; cap=remove ;;
  *) echo "usage: $0 on|off"; exit 1 ;;
esac
if grep -q '^AUTO_PUBLISH=' .env; then
  sed -i "s/^AUTO_PUBLISH=.*/AUTO_PUBLISH=${val}/" .env
else
  echo "AUTO_PUBLISH=${val}" >> .env
fi
# The pipeline account can only publish while auto-publish is on.
docker compose run --rm -T wpcli wp cap "$cap" sophie_pipeline publish_posts edit_published_posts >/dev/null
echo "Auto-publish is ${mode}."
