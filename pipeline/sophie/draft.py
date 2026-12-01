"""Step 1+2: Claude drafts the article from the brief, then a second pass edits it."""
from __future__ import annotations

import json
from datetime import date
from typing import Any

import yaml

from . import llm, store
from .config import settings
from .models import Article, Draft, EditResult, TopicIdeas

WRITER_SYSTEM = """You write articles for {site}, a home decor, gift guide and seasonal decor blog whose readers \
arrive mostly from Pinterest and Google, and buy through Etsy and Amazon links.

Your draft goes to the site owner, who reviews it for about 20 minutes, adds their own photos and first-hand \
opinions, and only then publishes. Write so that review is fast: accurate, specific, and clearly structured.

{voice}

Output rules:
- Follow the brief's title closely (you may tighten it). Hit the target number of product picks across sections.
- 1,500 to 2,500 words in total across intro, sections and closing.
- Each product pick is a product TYPE a reader can find on that store via the search query, unless you use a \
curated catalog item (then set catalog_id). Do not invent shop names, listing titles, ratings or reviews.
- body_md for product sections: 1-2 short framing paragraphs. Product details go in the product picks, not the body.
- Do not write disclosure text; the pipeline adds affiliate and AI disclosures.
- your_take_prompts must be questions only the owner can answer from real life.
"""

EDITOR_SYSTEM = """You are the line editor for {site}. You receive a draft article as JSON and return an improved \
version in the same shape, plus a short summary of your changes.

{voice}

Edit for:
1. Anything that sounds machine-written: banned words, stock phrases, uniform sentence rhythm, hedging, filler. \
Rewrite those lines so they sound like a specific person with taste.
2. Accuracy: remove or soften any claim you cannot stand behind. Any date, price, statistic or cultural/religious \
detail that needs checking goes into review_notes (keep the existing notes that still apply).
3. Usefulness: every product pick should say who it suits and why. Cut weak or duplicate picks; replace with better ones.
4. SEO basics: focus keyword in title, first paragraph, one heading and meta description. meta_description \
140-155 characters. Slug 3-7 words.
5. Pins: 6 distinct pin_variants with different angles (budget, recipient, style, number, urgency, how-to), each with its \
own specific image_prompt (different scene, composition and props per pin).
Keep the structure. Do not add disclosure text. Do not add fake first-hand experience.
"""

IDEAS_SYSTEM = """You plan content for {site}, a home decor, gift guide and seasonal decor blog with a recurring \
Moroccan decor theme. Traffic comes from Pinterest (users plan 45-90 days ahead) and Google. Income comes from \
Etsy and Amazon affiliate links and display ads, so favor topics with clear buying intent or big Pinterest demand."""


def _catalog_for(topic: dict[str, Any]) -> list[dict[str, Any]]:
    tags = {topic.get("category", ""), topic["id"]}
    out = []
    for item in store.load_catalog():
        item_tags = set(item.get("tags") or [])
        if not item_tags or item_tags & tags or any(t in topic["title"].lower() for t in item_tags):
            out.append({k: item.get(k) for k in ("id", "name", "store", "price_hint", "note") if item.get(k)})
    return out


def _brief(topic: dict[str, Any]) -> str:
    catalog = _catalog_for(topic)
    lines = [
        f"Today: {date.today().isoformat()}",
        f"Working title: {topic['title']}",
        f"Focus keyword: {topic.get('keyword', '')}",
        f"Category: {topic.get('category', '')}",
        f"Target product picks: {topic.get('items', 20)}",
        f"Pinterest board: {topic.get('board') or settings.default_board}",
        f"Should be live by: {topic.get('publish_by', 'evergreen')}",
        f"Notes from the owner: {topic.get('notes', 'none')}",
    ]
    if catalog:
        lines.append("Curated catalog items you may use (set catalog_id when you do):\n" + yaml.safe_dump(catalog, sort_keys=False))
    return "\n".join(lines)


def draft_topic(topic: dict[str, Any]) -> Draft:
    site = settings.site_name
    voice = store.voice()
    print(f"  drafting: {topic['title']}")
    article = llm.generate(WRITER_SYSTEM.format(site=site, voice=voice), _brief(topic), Article)
    print("  editing")
    edit = llm.generate(
        EDITOR_SYSTEM.format(site=site, voice=voice),
        "Brief:\n" + _brief(topic) + "\n\nDraft JSON:\n" + article.model_dump_json(indent=1),
        EditResult,
    )
    d = Draft(topic_id=topic["id"], article=edit.article, edit_summary=edit.changes_summary, created_at=store.now_iso())
    store.save_draft(d)
    store.mark(topic["id"], drafted_at=d.created_at, slug=d.article.slug)
    return d


def ideas(count: int) -> TopicIdeas:
    existing = [t["title"] for t in store.load_calendar()]
    prompt = (
        f"Today is {date.today().isoformat()}. Propose {count} new article topics for the next 4 months.\n"
        "Mix: gift guides by recipient or trend, Moroccan decor, seasonal decor timed 45-90 days before each event, "
        "budget roundups. Use the title pattern number + keyword + benefit where it fits.\n"
        f"Categories available: gift-guides, home-decor, seasonal-decor, moroccan-decor, entertaining, printables.\n"
        "Do not repeat these existing topics:\n- " + "\n- ".join(existing)
    )
    return llm.generate(IDEAS_SYSTEM.format(site=settings.site_name), prompt, TopicIdeas, effort="medium")


def ideas_to_yaml(result: TopicIdeas) -> str:
    rows = []
    for i in result.ideas:
        slug = "-".join(i.focus_keyword.lower().split())[:40]
        rows.append({
            "id": slug, "title": i.title, "category": i.category, "keyword": i.focus_keyword,
            "publish_by": i.publish_by or None, "items": 20, "status": "proposed", "notes": i.why,
        })
    return yaml.safe_dump({"topics": rows}, sort_keys=False, allow_unicode=True, width=120)
