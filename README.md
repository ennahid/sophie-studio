# Sophie Studio

A home decor, gift guide and seasonal decor blog (with a recurring Moroccan decor theme), plus the
pipeline that drafts its posts and pin images. Traffic comes from Pinterest and Google, and income from
Etsy and Amazon affiliate links, then display ads.

Strategy: https://claude.ai/artifact/3zr3mFsxWbgEBedKypd4Zu

## How a post gets made

```
content/calendar.yaml ─► sophie run ─► Claude draft ─► Claude edit ─► affiliate links ─► WordPress "Pending Review"
                                                                                              │
                                                       you: ~20 min in wp-admin  ◄────────────┘
                                                       (photos, your take, fact checks, humanize)
                                                              │ Publish
                                                              ▼
                                   sophie pins ─► 6 pin images + Pinterest bulk-upload CSV
```

**Nothing publishes itself.** The pipeline logs in as a `pipeline` WordPress user that can save posts
for review but cannot publish. A must-use plugin (`wordpress/mu-plugins/sophie-review-gate.php`) also
refuses to publish any post that still has `[[...]]` markers, or that has affiliate links but no
disclosure box. Each draft arrives with:

- `[[YOUR TAKE: ...]]`: questions only you can answer. Write 2 to 4 sentences from your own life.
- `[[ADD PHOTO: ...]]`: shots to take or add. Your own photos matter most on Moroccan posts.
- `[[REVIEW CHECKLIST]]`: facts, dates and prices to verify, and which links are still generic store searches.

Delete each marker once it's handled, then click Publish.

### Why the review step matters
Etsy's affiliate policy rejects sites with content that is "entirely AI-written" and requires AI use to
be disclosed. Amazon requires "significant commentary". Google's spam policy targets mass-produced pages
that add no value. A humanizer only changes the wording, so on its own it fixes none of this. What counts
is what you add: your photos, your opinions, and accurate details. Every post carries an affiliate + AI
disclosure line at the top for the same reason.

## Daily use (on the server)

```bash
cd /opt/sophie
docker compose run --rm pipeline sophie status          # queue and progress
docker compose run --rm pipeline sophie run --next 3    # draft 3 topics -> Pending Review
docker compose run --rm pipeline sophie run ramadan-decor   # a specific topic
docker compose run --rm pipeline sophie preview ramadan-decor  # Markdown + HTML copy for a humanizer tool
docker compose run --rm pipeline sophie push ramadan-decor     # re-send a draft (only while still unpublished)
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

### Model
Default is `claude-sonnet-5-5` for both the draft and edit passes. Set `CLAUDE_MODEL=claude-opus-5-5` in `.env` for
the strongest writer at roughly twice the cost. Each run prints its token usage to the log.

### Topics and products
- `content/calendar.yaml`: the queue. The pipeline drafts `status: queued` topics from top to bottom.
- `content/products.yaml`: specific listings you've checked. The writer prefers these over generic store
  searches, and specific listings convert better.
- `content/voice.md`: the voice and the hard rules the writer follows (no fake first-hand claims, no invented stats).

### Affiliate IDs
Until you add your IDs to `.env`, links go to plain Etsy and Amazon search pages, and the review box says so.
- `AMAZON_TAG`: your Associates tracking ID (e.g. `sophiestudio-20`).
- `RAKUTEN_ID` + `ETSY_RAKUTEN_MID`: Etsy's program runs on Rakuten Advertising. Links are built as
  Rakuten deep links (`click.linksynergy.com/deeplink?id=…&mid=…&murl=…`).

After adding them, re-push unpublished drafts with `sophie push --all` or `sophie push <id>`.

## Server setup (one time)

Point your domain's A record (and `www`) at the server first, then as root:

```bash
git clone https://github.com/ennahid/sophie-studio /opt/sophie && cd /opt/sophie
DOMAIN=yourdomain.com ADMIN_EMAIL=you@example.com bash scripts/setup-vps.sh
nano .env    # add ANTHROPIC_API_KEY (and affiliate IDs when you have them)
```

This installs Docker, opens only ports 22/80/443, and starts WordPress, MariaDB and Caddy (automatic
HTTPS). It then installs the Kadence theme and Rank Math, creates the categories and draft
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
