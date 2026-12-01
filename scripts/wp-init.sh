#!/usr/bin/env bash
# Configures a fresh WordPress: install, theme, plugins, categories, pages, and the
# restricted "pipeline" user + application password. Safe to re-run.
set -euo pipefail
cd "$(dirname "$0")/.."
# Load .env literally (values may contain spaces)
while IFS='=' read -r k v; do [[ $k =~ ^[A-Z_][A-Z0-9_]*$ ]] && export "$k=$v"; done < .env

wp() { docker compose run --rm -T wpcli wp "$@"; }

echo "  waiting for WordPress files..."
for i in $(seq 1 60); do
  docker compose exec -T wordpress test -f /var/www/html/wp-config.php && break
  sleep 2
done

if ! wp core is-installed 2>/dev/null; then
  wp core install --url="${SITE_URL:-https://${DOMAIN}}" --title="${SITE_NAME}" \
    --admin_user="${ADMIN_USER}" --admin_password="${ADMIN_PASSWORD}" \
    --admin_email="${ADMIN_EMAIL}" --skip-email
fi

wp option update blogdescription "${SITE_TAGLINE}"
wp option update timezone_string "America/New_York"
wp rewrite structure '/%postname%/' --hard
wp option update default_comment_status closed
wp option update default_ping_status closed

# Remove the default sample content
wp post delete 1 --force 2>/dev/null || true
wp post delete 2 --force 2>/dev/null || true
wp plugin delete hello akismet 2>/dev/null || true

# Fast lightweight theme + SEO (sitemaps, schema, Pinterest rich pin metadata) + caching
wp theme install kadence --activate || echo "  WARNING: could not install the Kadence theme (re-run this script later)"
wp plugin install seo-by-rank-math cache-enabler --activate || echo "  WARNING: could not install plugins (re-run this script later)"


# Categories used by the pipeline (slug = what content/calendar.yaml refers to)
for pair in "gift-guides:Gift Guides" "home-decor:Home Decor" "seasonal-decor:Seasonal Decor" "entertaining:Entertaining" "printables:Printables"; do
  slug="${pair%%:*}"; name="${pair#*:}"
  wp term get category "$slug" --by=slug >/dev/null 2>&1 || wp term create category "$name" --slug="$slug" >/dev/null
done

# Required pages (drafts: fill in and publish them yourself)
for t in "About" "Contact" "Privacy Policy" "Affiliate Disclosure"; do
  if [ -z "$(wp post list --post_type=page --title="$t" --field=ID)" ]; then
    wp post create --post_type=page --post_status=draft --post_title="$t" \
      --post_content="[[Write this page before launch]]" >/dev/null
  fi
done

# Restricted pipeline account: can write and upload, cannot publish.
if ! wp role exists sophie_pipeline 2>/dev/null; then
  wp role create sophie_pipeline "Pipeline (no publish)" --clone=contributor
fi
wp cap add sophie_pipeline upload_files manage_categories >/dev/null
if ! wp user get "${WP_PIPELINE_USER}" >/dev/null 2>&1; then
  wp user create "${WP_PIPELINE_USER}" "pipeline@${DOMAIN}" --role=sophie_pipeline \
    --user_pass="$(openssl rand -hex 24)" --display_name="Pipeline" >/dev/null
fi
# Byline shown on posts
wp user update "${WP_PIPELINE_USER}" --display_name="${AUTHOR_NAME:-${SITE_NAME} Editors}" >/dev/null
if ! grep -qE '^WP_PIPELINE_APP_PASSWORD=.+' .env; then
  pw=$(wp user application-password create "${WP_PIPELINE_USER}" sophie-pipeline --porcelain | tr -d '\r\n')
  sed -i "s|^WP_PIPELINE_APP_PASSWORD=.*|WP_PIPELINE_APP_PASSWORD=${pw}|" .env
  echo "  pipeline application password saved to .env"
fi
echo "  WordPress configured."
