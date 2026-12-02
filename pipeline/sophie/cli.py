"""sophie: the Sophie Studio content pipeline.

  sophie status                 what's queued, drafted, waiting for review
  sophie run --next 3           draft + edit + send the next 3 topics to WordPress (Pending Review)
  sophie draft <id> | --next N  draft + edit only (saved in data/drafts/)
  sophie push <id> | --all      send drafts to WordPress as Pending Review
  sophie import <id> [--push]   load a hand-written post from content/handwritten/<id>.json (no API calls)
  sophie preview <id>           write the draft as Markdown + HTML to data/drafts/ (for humanizer tools)
  sophie ideas --count 20       propose new topics into data/ideas-<date>.yaml for you to approve
  sophie pins                   pin images + Pinterest bulk CSV for posts you published
  sophie check-links            report broken affiliate links in published posts
  sophie cost                   Claude + AI image spend so far and per post
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from datetime import date, timedelta

import requests

from . import render, store
from .config import DATA, post_format, settings


def cmd_status(_a) -> None:
    state = store.load_state()["topics"]
    print(f"{'id':32} {'status':10} {'drafted':12} {'in WordPress':14} publish by")
    for t in store.load_calendar():
        s = state.get(t["id"], {})
        print(f"{t['id']:32} {t['status']:10} {(s.get('drafted_at') or '-')[:10]:12} "
              f"{('#' + str(s['wp_id'])) if s.get('wp_id') else '-':14} {t.get('publish_by') or ''}")


def _draft(topic_ids: list[str], nxt: int | None) -> list[str]:
    from .draft import draft_topic
    topics = [store.topic(i) for i in topic_ids] if topic_ids else store.next_topics(nxt or 1)
    if not topics:
        print("Nothing queued. Add topics to content/calendar.yaml (status: queued).")
        return []
    done = []
    for t in topics:
        try:
            d = draft_topic(t)
            print(f"  saved data/drafts/{t['id']}.json ({sum(len(s.products) for s in d.article.sections)} picks)")
            done.append(t["id"])
        except Exception as e:  # noqa: BLE001 - keep going with the other topics
            print(f"  FAILED {t['id']}: {e}", file=sys.stderr)
    return done


def cmd_draft(a) -> None:
    _draft(a.ids, a.next)


def _push(topic_id: str) -> None:
    from . import photos
    from .wp import WP
    d = store.load_draft(topic_id)
    t = store.topic(topic_id)
    wp = WP()
    fmt = post_format(t)
    src = settings.image_source
    if src == "ai" and not d.media and not d.section_media:
        from . import ai_images
        d.media, d.section_media = ai_images.for_post(wp, d, fmt)
        store.save_draft(d)
    if src == "stock" and not d.media and settings.stock_key:
        # Ideas posts get one featured image here; each idea gets its own vertical photo below.
        d.media = (photos.fetch_and_upload(wp, d.article.photo_queries, d.article.slug, want=1)
                   if fmt == "ideas" else photos.fetch_and_upload(wp, d.article.photo_queries, d.article.slug))
        store.save_draft(d)
    if src == "stock" and fmt == "ideas" and not d.section_media and settings.stock_key:
        d.section_media = photos.fetch_for_sections(wp, d.article.sections, d.article.slug)
        store.save_draft(d)
    if fmt == "picks" and settings.product_photos == "stock" and not d.pick_media and settings.stock_key:
        d.pick_media = photos.fetch_for_picks(wp, d.article.sections, d.article.slug)
        store.save_draft(d)
    from . import product_images
    picks = [p for sec in d.article.sections for p in sec.products]
    d.product_media, photo_notes = product_images.ensure_uploaded(wp, picks, render.catalog_by_id())
    auto = settings.auto_publish
    content, notes = render.render(d, review=not auto, fmt=fmt)
    notes += photo_notes
    post = wp.upsert_post(
        d.wp_id,
        title=d.article.title,
        slug=d.article.slug,
        content=content,
        excerpt=d.article.meta_description,
        categories=wp.category_ids([t.get("category", "")]),
        meta_description=d.article.meta_description,
        focus_keyword=d.article.focus_keyword,
        pins_json=json.dumps({
            "board": t.get("board") or d.article.pinterest_board or settings.default_board,
            "keyword": d.article.focus_keyword,
            "pins": [v.model_dump() for v in d.article.pin_variants],
        }),
        status="publish" if auto else "pending",
        featured_media=d.media[0]["id"] if d.media else None,
    )
    d.wp_id, d.wp_link, d.pushed_at = post["id"], post.get("link", ""), store.now_iso()
    store.save_draft(d)
    store.mark(topic_id, wp_id=post["id"], pushed_at=d.pushed_at)
    if notes:
        notes_path = DATA / "reviews" / f"{topic_id}.txt"
        notes_path.parent.mkdir(parents=True, exist_ok=True)
        notes_path.write_text("\n".join(f"- {n}" for n in notes) + "\n")
    if post.get("status") == "publish":
        print(f"  {topic_id} -> PUBLISHED #{post['id']}: {post.get('link', '')} ({len(d.media)} photos)")
        if notes:
            print(f"    {len(notes)} things worth spot-checking: data/reviews/{topic_id}.txt")
    else:
        print(f"  {topic_id} -> WordPress #{post['id']} (Pending Review, {len(d.media)} photos). Edit: {settings.wp_url}/wp-admin/post.php?post={post['id']}&action=edit")
        if notes:
            print(f"    {len(notes)} things to check are in the review box at the bottom of the post")


def cmd_push(a) -> None:
    ids = a.ids
    if a.all:
        state = store.load_state()["topics"]
        ids = [k for k, v in state.items() if v.get("drafted_at") and not v.get("pushed_at")]
    if not ids:
        print("Nothing to push.")
    for i in ids:
        try:
            _push(i)
        except Exception as e:  # noqa: BLE001
            print(f"  FAILED {i}: {e}", file=sys.stderr)


def _release_old_photos(topic_id: str) -> int | None:
    """Free the old draft's stock photo ids for reuse; return its WordPress post id so re-import updates that post."""
    try:
        old = store.load_draft(topic_id)
    except (Exception, SystemExit):  # noqa: BLE001  (no earlier draft: load_draft exits)
        return None
    ids = {str(m.get("stock_id")) for m in [*old.media, *old.section_media.values(), *old.pick_media.values()]
           if m.get("stock_id")}
    if ids:
        state = store.load_state()
        used = state.setdefault("photos", {}).setdefault("used_pexels_ids", [])
        state["photos"]["used_pexels_ids"] = [x for x in used if str(x) not in ids]
        store.save_state(state)
    return old.wp_id


def cmd_import(a) -> None:
    """Load hand-written posts from content/handwritten/<id>.json (Article JSON): no API calls."""
    from . import quality
    from .config import CONTENT, post_format
    from .models import Article, Draft
    for i in a.ids:
        path = CONTENT / "handwritten" / f"{i}.json"
        t = store.topic(i)
        art = Article.model_validate(json.loads(path.read_text()))
        issues = quality.lint(art, int(t.get("items", 20)), post_format(t))
        for x in issues:
            print(f"  lint {i}: {x}")
        # Re-import fetches fresh photos (old ones may be picked again if they still fit) and updates the same post.
        old_wp_id = _release_old_photos(i) or store.topic(i).get("wp_id")
        d = Draft(topic_id=i, article=art, edit_summary="Hand-written (no API)", created_at=store.now_iso(),
                  wp_id=old_wp_id)
        store.save_draft(d)
        store.mark(i, drafted_at=d.created_at, slug=art.slug)
        print(f"  imported {i}: {sum(len(s.products) for s in art.sections)} picks, {len(art.sections)} sections")
        if a.push:
            try:
                _push(i)
            except Exception as e:  # noqa: BLE001
                print(f"  FAILED push {i}: {e}", file=sys.stderr)


def cmd_run(a) -> None:
    for i in _draft(a.ids, a.next):
        try:
            _push(i)
        except Exception as e:  # noqa: BLE001
            print(f"  FAILED push {i}: {e}", file=sys.stderr)


def cmd_preview(a) -> None:
    d = store.load_draft(a.id)
    base = DATA / "drafts" / a.id
    base.with_suffix(".md").write_text(render.to_markdown(d))
    content, _ = render.render(d, review=not settings.auto_publish, fmt=post_format(store.topic(a.id)))
    base.with_suffix(".html").write_text(f"<!doctype html><meta charset=utf-8><title>{d.article.title}</title>"
                                         f"<body style='max-width:760px;margin:auto;font-family:Georgia'>"
                                         f"<h1>{d.article.title}</h1>{content}</body>")
    print(f"  wrote {base}.md and {base}.html")


def cmd_ideas(a) -> None:
    from .draft import ideas, ideas_to_yaml
    result = ideas(a.count)
    out = DATA / f"ideas-{date.today().isoformat()}.yaml"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("# Proposed topics. Copy the ones you like into content/calendar.yaml and set status: queued\n" + ideas_to_yaml(result))
    print(f"  {len(result.ideas)} ideas -> {out}")


def cmd_pins(a) -> None:
    from . import pins
    from .wp import WP

    state = store.load_state()
    done = set(state.setdefault("pins", {}).setdefault("done_post_ids", []))
    by_wp = {v.get("wp_id"): k for k, v in state["topics"].items() if v.get("wp_id")}
    wp = WP()
    posts = [p for p in wp.published_posts() if p["id"] not in done]
    if a.post_id:
        posts = [p for p in wp.published_posts() if p["id"] == a.post_id]
    if not posts:
        print("No newly published posts.")
        return
    csv_path = pins.csv_rows_path()
    start = date.today() + timedelta(days=1)
    for post in posts:
        topic_id = by_wp.get(post["id"])
        title = pins.strip_html(post["title"]["rendered"])
        board, keyword = settings.default_board, ""
        variants = []
        if topic_id and store.draft_path(topic_id).exists():
            d = store.load_draft(topic_id)
            variants = [(v.overlay_text, v.title, v.description) for v in d.article.pin_variants]
            board = store.topic(topic_id).get("board") or d.article.pinterest_board or board
            keyword = d.article.focus_keyword
        if not variants:
            excerpt = pins.strip_html(post.get("excerpt", {}).get("rendered", ""))[:450]
            variants = [(title, title[:100], excerpt)]
        photos = pins.load_photos(post, topic_id)
        slots = pins.schedule_slots(state, len(variants), a.per_day, start)
        out_dir = DATA / "pins" / post["slug"]
        out_dir.mkdir(parents=True, exist_ok=True)
        rows = []
        for i, ((overlay, ptitle, desc), when) in enumerate(zip(variants, slots)):
            photo = photos[i % len(photos)] if photos else None
            img = pins.make_pin(overlay, photo, i, seed=post["id"])
            path = out_dir / f"{post['slug']}-pin-{i + 1}.jpg"
            img.save(path, "JPEG", quality=90, optimize=True)
            media = wp.upload(path, alt=overlay)
            rows.append([ptitle[:100], media["source_url"], board, "", desc[:500], post["link"], when, keyword])
        with csv_path.open("a", newline="") as fh:
            csv.writer(fh).writerows(rows)
        done.add(post["id"])
        state["pins"]["done_post_ids"] = sorted(done)
        store.save_state(state)
        print(f"  {post['slug']}: {len(rows)} pins, first on {slots[0][:10]}")
    print(f"Upload {csv_path} in Pinterest: Create > Bulk create Pins. Boards must already exist with those exact names.")


def cmd_check_links(_a) -> None:
    from .wp import WP
    posts = WP().published_posts()
    bad = []
    s = requests.Session()
    s.headers["User-Agent"] = "Mozilla/5.0 (compatible; sophie-linkcheck/0.1)"
    for p in posts:
        for url in set(re.findall(r'href="([^"]+)"[^>]*rel="[^"]*sponsored', p["content"]["rendered"])):
            url = url.replace("&amp;", "&")
            try:
                r = s.get(url, timeout=20, allow_redirects=True)
                code = r.status_code
            except requests.RequestException as e:
                code = f"error {type(e).__name__}"
            if code in (404, 410) or isinstance(code, str):
                bad.append((p["link"], url, code))
    report = DATA / "reports" / f"links-{date.today().isoformat()}.txt"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text("\n".join(f"{c}\t{u}\t{l}" for l, u, c in bad) or "all links ok\n")
    print(f"  {len(bad)} broken links -> {report}")


# $ per million tokens: (input, output, cache read, cache write). Check current prices before relying on these.
PRICES = {
    "claude-sonnet-5-5": (2.0, 10.0, 0.10, 2.50),
    "claude-opus-5-5": (4.0, 20.0, 0.20, 5.00),
    "claude-haiku-5-5": (0.10, 0.50, 0.01, 0.125),
}


def cmd_cost(_a) -> None:
    path = DATA / "usage.csv"
    rows = list(csv.DictReader(path.open())) if path.exists() else []
    if not rows:
        print("  No Claude usage logged yet.")
    total, drafts, unknown = 0.0, 0, set()
    for r in rows:
        key = next((k for k in PRICES if r["model"].startswith(k)), None)
        if not key:
            unknown.add(r["model"])
            continue
        pi, po, pr, pw = PRICES[key]
        total += (int(r["input"]) * pi + int(r["output"]) * po + int(r["cache_read"]) * pr + int(r["cache_write"]) * pw) / 1e6
        drafts += r["step"] == "EditResult"
    print(f"  Claude: {len(rows)} calls, {drafts} finished drafts, about ${total:.2f} in total")
    if drafts:
        print(f"  Claude: about ${total / drafts:.2f} per post")
    if unknown:
        print(f"  (no price table for: {', '.join(sorted(unknown))})")
    img_path = DATA / "image_usage.csv"
    if img_path.exists():
        imgs = list(csv.DictReader(img_path.open()))
        credits = sum(float(r["credits"] or 0) for r in imgs)
        usd = credits * settings.kie_usd_per_credit
        print(f"  AI images: {len(imgs)} images, {credits:g} credits, about ${usd:.2f} "
              f"(at ${settings.kie_usd_per_credit}/credit; set KIE_USD_PER_CREDIT if your plan differs)")
        if drafts:
            print(f"  Total: about ${(total + usd) / drafts:.2f} per post")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="sophie", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status").set_defaults(fn=cmd_status)
    for name, fn in (("draft", cmd_draft), ("run", cmd_run)):
        p = sub.add_parser(name)
        p.add_argument("ids", nargs="*")
        p.add_argument("--next", type=int, default=None)
        p.set_defaults(fn=fn)
    p = sub.add_parser("import")
    p.add_argument("ids", nargs="+")
    p.add_argument("--push", action="store_true")
    p.set_defaults(fn=cmd_import)
    p = sub.add_parser("push")
    p.add_argument("ids", nargs="*")
    p.add_argument("--all", action="store_true")
    p.set_defaults(fn=cmd_push)
    p = sub.add_parser("preview")
    p.add_argument("id")
    p.set_defaults(fn=cmd_preview)
    p = sub.add_parser("ideas")
    p.add_argument("--count", type=int, default=20)
    p.set_defaults(fn=cmd_ideas)
    p = sub.add_parser("pins")
    p.add_argument("--post-id", type=int)
    p.add_argument("--per-day", type=int, default=8)
    p.set_defaults(fn=cmd_pins)
    sub.add_parser("check-links").set_defaults(fn=cmd_check_links)
    sub.add_parser("cost").set_defaults(fn=cmd_cost)
    a = ap.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
