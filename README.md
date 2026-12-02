# Sophie Studio

A home decor, gift guide and seasonal decor blog for US, UK, Canadian and Australian readers, plus the
pipeline that writes its posts and pins. Traffic comes from Pinterest first. Income comes from display ads first
(Journey by Mediavine once traffic allows) and a few Amazon affiliate links per post.

Strategy: https://claude.ai/artifact/3zr3mFsxWbgEBedKypd4Zu

## How a post gets made

```
content/calendar.yaml ─► sophie run ─► Claude draft ─► Claude edit ─► Amazon links + AI images
                                                                              │
                                    AUTO_PUBLISH=true ─► live on the blog ◄───┤
                                    AUTO_PUBLISH=false ─► WordPress "Pending Review" (you publish)
                                                                              │
                                    Pin Board (wp-admin) / sophie pins ─► Pinterest
```

The writer and editor follow `content/voice.md`: Pinterest-first titles, scannable posts, an "Our top picks"
box and an "Editor's take" with real opinions grounded in reasons, and humanizer-style rules (varied rhythm,
plain words, a banned-phrase list). Neither invents personal experiences such as "we tested" or "my sister loved it". Each post gets 3
AI images from Kie.ai (one per idea plus a featured image, captioned "AI-generated image"), or Pexels photos as a
fallback when only `PEXELS_API_KEY` is set.

### Publishing modes
- **Auto-publish** (`bash scripts/set-auto-publish.sh on`): posts go live as soon as they're written. Things
  worth a spot check are listed in `data/reviews/<topic>.txt`.
- **Review** (`bash scripts/set-auto-publish.sh off`): posts wait as Pending Review with a checklist box at
  the bottom. The pipeline account loses its publish permission again.

Either way, a must-use plugin (`wordpress/mu-plugins/sophie-review-gate.php`) refuses to publish a post that
still has `[[...]]` markers, or that has affiliate links but no disclosure box. Every post carries an
affiliate + AI disclosure line at the top.

## Daily use (on the server)

```bash
cd /opt/sophie
docker compose run --rm pipeline sophie status          # queue and progress
docker compose run --rm pipeline sophie run --next 3    # draft 3 topics -> Pending Review
docker compose run --rm pipeline sophie run vday-home-decor   # a specific topic
docker compose run --rm pipeline sophie preview vday-home-decor  # Markdown + HTML copy for a humanizer tool
docker compose run --rm pipeline sophie push vday-home-decor     # re-send a draft (only while still unpublished)
docker compose run --rm pipeline sophie ideas --count 20       # new topic ideas -> data/ideas-<date>.yaml
docker compose run --rm pipeline sophie pins             # pins for posts published since last run
docker compose run --rm pipeline sophie check-links      # broken affiliate links report
docker compose run --rm pipeline sophie cost             # Claude spend so far and per post
```

The cron jobs installed by `setup-vps.sh` (server time):

| When | What |
|---|---|
| 03:15 daily | Backup of database + uploads to `backups/` (14 days kept) |
| 05:00 daily | `sophie run --next 3`: 3 new drafts waiting in Pending Review (about 21 a week) |
| 05:30 daily | `sophie pins` for anything you published |
| 06:00 Mondays | `sophie check-links` -> `data/reports/` |

Change the number of daily drafts in `/etc/cron.d/sophie`.

### Pins
`sophie pins` makes 6 pin images (1000x1500) per published post. It uses your photos from
`data/photos/<topic-id>/` and the post's featured image, and falls back to a zellige-style pattern design.
It uploads the images to the media library and writes `data/pins/pinterest-bulk-<date>.csv`, with
publish dates spread over the next few weeks (at most 8 pins a day). Upload that CSV in Pinterest under
**Create > Bulk create Pins**. Pinterest then schedules the pins itself, so no unapproved automation
touches your account. Create the boards named in `content/calendar.yaml` first.

### Pin Board (wp-admin → Pin Board)
A kanban board with **To create**, **Ready** and **Posted** columns, holding 6 pin ideas for each published post.
Each card has the overlay text, pin title, description, link, board and an **image prompt** you can paste into
ChatGPT, each with a Copy button. Make the picture, drop it into your pin template with the overlay text, post it on
Pinterest, and move the card along. Posts you wrote by hand get one basic card. `sophie pins` (template images +
bulk CSV) still works if you'd rather not make images by hand.

### Images
Set `KIE_API_KEY` in `.env` (from kie.ai, under API keys) and each post gets AI images: a featured image plus one tall
image per idea on decor posts, or 3 scene images on gift guides. `KIE_IMAGE_MODEL` picks the model (default `z-image`,
the cheapest), `IMAGE_STYLE` sets the look added to every prompt, and `IMAGE_SOURCE=pexels|none` switches them off.
`sophie cost` shows the image credits next to the Claude spend (`KIE_USD_PER_CREDIT`, default 0.005).

### Ads
Posts are built for in-content ads: 1,600-2,400 words in plain paragraphs, one heading and image per idea, and no
manual ad slots, because Journey/Mediavine place their own ads between paragraphs. When you're approved, add their
ads.txt line. Posts already have a 320px sidebar on wide screens, where Journey puts its sticky sidebar ad. The look of the site lives in `wordpress/themes/sophie` (see its README).

### Model
Default is `claude-sonnet-5-5` for both the draft and edit passes. Set `CLAUDE_MODEL=claude-opus-5-5` in `.env` for
the strongest writer at roughly twice the cost. Each run prints its token usage to the log.

### Topics and products
- `content/calendar.yaml`: the queue. The pipeline drafts `status: queued` topics from top to bottom.
- `content/products.yaml`: specific listings you've checked. The writer prefers these over generic store
  searches, and specific listings convert better.
- Post formats: gift guides use product cards ("picks"). Home decor, seasonal decor and entertaining topics use
  "ideas": 15-25 numbered ideas, each with its own tall AI image (with a Pinterest Save button on hover) and a
  short "Get the look" list of 0-2 Amazon links. Override with `format:` on a topic in `content/calendar.yaml`.
- Card photos: with `PIXABAY_API_KEY` (or `PEXELS_API_KEY`) set, each gift-guide product card gets a free stock photo of that kind of item
  (credited; it shows the type of product, not the exact listing). `PRODUCT_PHOTOS=off` removes them.
- Product photos: a card shows a photo only when its `products.yaml` item has `image` + `image_credit` (your own
  photo, or a seller's photo they said you can use). Store photos are never copied. Amazon cards show no price,
  because Amazon only allows prices pulled live from its API.
- `content/voice.md`: the voice and the hard rules the writer follows (no fake first-hand claims, no invented stats).

### Affiliate IDs
Until you add `AMAZON_TAG` to `.env`, links go to plain Amazon search pages, and the review notes say so.
- `AMAZON_TAG`: your Associates tracking ID (e.g. `sophiestudio-20`).

After adding them, re-push unpublished drafts with `sophie push --all` or `sophie push <id>`.

## Server setup (one time)

Point your domain's A record (and `www`) at the server first, then as root:

```bash
git clone https://github.com/ennahid/sophie-studio /opt/sophie && cd /opt/sophie
DOMAIN=yourdomain.com ADMIN_EMAIL=you@example.com bash scripts/setup-vps.sh
nano .env    # add ANTHROPIC_API_KEY (and affiliate IDs when you have them)
```

This installs Docker, opens only ports 22/80/443, and starts WordPress, MariaDB and Caddy (automatic
HTTPS). It then activates the Sophie Studio theme (`wordpress/themes/sophie`) and installs Rank Math, creates the categories and draft
About/Contact/Privacy/Disclosure pages, and creates the no-publish `pipeline` user with an application
password. All generated passwords go into `.env`, which is never committed.

To update later: `bash scripts/deploy.sh`.

## Layout

```
docker-compose.yml        WordPress + MariaDB + Caddy, plus wpcli/pipeline tool containers
Caddyfile                 HTTPS reverse proxy
wordpress/mu-plugins/     review gate + SEO field handling
scripts/                  setup-vps.sh, wp-init.sh, backup.sh, deploy.sh
content/                  calendar, products, voice (edit these)
pipeline/sophie/          the Python pipeline (Claude API, WordPress REST, Pillow pins)
data/                     drafts, pins, state, reports (on the server, not in git)
```
