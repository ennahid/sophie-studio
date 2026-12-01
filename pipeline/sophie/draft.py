"""Step 1+2: Claude drafts the article from the brief, then a second pass edits it."""
from __future__ import annotations

import json
from datetime import date
from typing import Any

import yaml

from . import llm, quality, store
from .config import post_format, settings
from .models import Article, Draft, EditResult, TopicIdeas

AUDIENCE = """Audience: English-speaking shoppers in the US first, then the UK, Canada and Australia, mostly women \
25-55 planning gifts, holidays and home updates from Pinterest. Use American English spelling, prices in USD, and US \
holidays, seasons and shopping habits (Amazon Prime shipping, order-by dates)."""

HUMAN_STYLE = """Writing style (applies to every sentence you write):
- Write like a sharp magazine editor talking to a friend: contractions, plain words, a clear opinion.
- Vary rhythm on purpose: mix short punchy sentences with longer ones. Never three sentences in a row of similar length.
- Lead with the concrete: materials, sizes, colors, where it goes, who it's for. Cut anything that would fit any product.
- Have a point of view: say what's overrated, what's worth paying more for, what to skip.
- No hedging stacks ("can help", "may be able to"), no "whether you're X or Y", no "not just X, it's Y", no tidy lists \
of three adjectives, no summary sentence at the end of each paragraph, no rhetorical-question openers, no em-dashes.
- Banned words: delve, elevate, unleash, embark, tapestry, testament, nestled, realm, game-changer, curated, seamless, \
effortless, timeless (more than once), must-have (more than once), perfect for (more than once), "look no further"."""

WRITER_SYSTEM = """You write articles for {site}, a home decor, gift guide and seasonal decor blog whose readers \
arrive from Pinterest (the main traffic source) on their phones. The site earns mainly from display ads, so posts \
must be genuinely useful and worth reading to the end; a few Amazon links help where a reader would want to buy. They tapped a \
pin with a promise ("30 handmade gifts under $40"); the first screen must deliver on it, and the post must be easy to \
scan with a thumb: short paragraphs, clear headings, product cards. Posts are published without a \
separate human edit, so they must be accurate, specific and ready to read.

""" + AUDIENCE + """

""" + HUMAN_STYLE + """

{voice}

Output rules:
- Follow the brief's title closely (you may tighten it). Hit the target number of picks or ideas in the brief.
- The brief says which post format to use (ideas or picks). Follow its format rules exactly.
- Each product pick is a product TYPE a reader can find on that store via the search query, unless you use a \
curated catalog item (then set catalog_id). Do not invent shop names, listing titles, ratings or reviews.
- Picks format: body_md for product sections is 1-2 short framing paragraphs; product details go in the picks.
- Do not write disclosure text; the pipeline adds affiliate and AI disclosures.
- Opinions come from reasoning about the product (materials, price, use, who it suits), never from invented \
personal experience. Do not claim you or anyone bought, tested, gave or received anything.
- Dates and prices you are unsure of go into review_notes and are phrased cautiously in the text.
- Every product pick is sold on Amazon (store "amazon"). Choose things Amazon really carries, described the way a \
shopper would search for them.
- Never state a price for an Amazon pick in the text; Amazon allows only prices pulled live from its API. \
Leave price_hint as a rough band; the site hides it for Amazon.
- Quality bar: every pick earns its place with a specific reason and an honest skip_if (the catch, or who it's \
wrong for). No filler picks, no two blurbs alike, nothing that could describe any product. Follow the structure \
given in the brief.
"""

EDITOR_SYSTEM = """You are the line editor for {site}. You receive a draft article as JSON and return an improved \
version in the same shape, plus a short summary of your changes. The article is published straight after your edit.

""" + AUDIENCE + """

""" + HUMAN_STYLE + """

{voice}

Edit for:
1. Anything that sounds machine-written: banned words, stock phrases, uniform sentence rhythm, hedging, filler, \
predictable structure. Rewrite those lines so they sound like a specific person with taste. Read every product "why" \
and make sure no two start the same way.
2. Accuracy: remove or soften any claim you cannot stand behind (dates, prices, materials, shipping). Anything still \
uncertain stays cautious in the text and goes into review_notes. Remove any invented personal experience.
3. Usefulness: every product pick should say who it suits and why. Cut weak or duplicate picks; replace with better ones.
4. Pinterest first: Pinterest is a keyword search engine, so the focus keyword goes in the title, first paragraph, \
one heading, and every pin title and description. The title must make a specific, clickable promise (number + \
keyword + benefit) that the post delivers in its first screen. Keep paragraphs to 1-3 sentences for phone reading. \
meta_description 140-155 characters (Pinterest shows it in rich pins). Slug 3-7 words.
5. top_picks_md and editors_take_md must state real opinions with reasons. Follow the format rules in the brief: \
picks posts need an honest skip_if on every pick and a 5-row comparison table; ideas posts need one idea per numbered \
section, 70-110 words each with a catch, a specific image_prompt that matches its heading, and an empty comparison. \
Every post needs 3 image_prompts, the first being the hero scene.
6. Pins: 6 distinct pin_variants with different angles (budget, recipient, style, number, urgency, how-to), each with its \
own specific image_prompt (different scene, composition and props per pin). overlay_text is what earns the click: \
specific and curiosity-driven ("Gifts She'll Actually Use", "Under $25 and Still Thoughtful"), never generic \
("Great Gift Ideas"). Pin titles lead with the keyword; descriptions read naturally and include 2-3 related search terms.
Keep the structure. Do not add disclosure text.
"""

FORMAT_RULES = {
    "ideas": """Post format: IDEAS (an image-led inspiration list, the format decor readers on Pinterest save most).
- Every section is ONE idea. heading: "N. " + a specific, visual name for it (e.g. "7. Sage Cabinets With Unlacquered \
Brass Pulls"), numbered from 1. No other sections: the intro, top picks, editor's take and closing carry the rest.
- body_md: 70-110 words in 2-3 short paragraphs. What it looks like (colors, materials, sizes, where in the room), \
how to pull it off, roughly what it costs, and one honest catch written into the text ("The catch: ...").
- products: 0-2 Amazon "get the look" pieces, only where a specific item helps a reader recreate the idea (about \
half the ideas). why is ONE short sentence (8-20 words). skip_if may be empty for these.
- image_prompt: required for every idea. It must show THIS idea exactly (the room, colors, materials, key pieces, \
angle, light), so the picture matches the heading. Vary rooms, angles and palettes across ideas.
- photo_query: 2-5 words for a stock-photo fallback.
- top_picks_md: 3 bullets naming the favorite idea overall, the cheapest to pull off, and the boldest, with a reason each.
- comparison: leave it empty for ideas posts.
- 1,600 to 2,400 words in total.""",
    "picks": """Post format: PICKS (a product gift guide with product cards).
- Group the picks into 3-6 themed sections as the structure line says. Each pick is a full product card: 1-3 \
sentence why, an honest skip_if, a price band.
- comparison: the 5 strongest picks.
- 1,500 to 2,500 words in total.""",
}

IDEAS_SYSTEM = """You plan content for {site}, a home decor, gift guide and seasonal decor blog for US, UK, Canadian \
and Australian readers. Traffic comes from Pinterest (users plan 45-90 days ahead) and Google. Income comes from \
display ads first and Amazon links second, so favor topics with big Pinterest demand (ideas, inspiration, seasonal \
decor) and some with buying intent. \
Follow the US holiday calendar."""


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
        FORMAT_RULES[post_format(topic)],
        f"Target number of {'ideas' if post_format(topic) == 'ideas' else 'product picks'}: {topic.get('items', 20)}",
        f"Pinterest board: {topic.get('board') or settings.default_board}",
        f"Should be live by: {topic.get('publish_by', 'evergreen')}",
        f"Notes from the owner: {topic.get('notes', 'none')}",
        quality.variation(topic["id"], post_format(topic)),
    ]
    if catalog:
        lines.append("Curated catalog items you may use (set catalog_id when you do):\n" + yaml.safe_dump(catalog, sort_keys=False))
    return "\n".join(lines)


def draft_topic(topic: dict[str, Any]) -> Draft:
    site = settings.site_name
    voice = store.voice()
    print(f"  drafting: {topic['title']}")
    article = llm.generate(WRITER_SYSTEM.format(site=site, voice=voice), _brief(topic), Article)
    issues = quality.lint(article, int(topic.get("items", 20)), post_format(topic))
    print(f"  editing ({len(issues)} quality issues to fix)")
    fix = ("\n\nAutomated quality check found these problems in the draft. Fix every one:\n- " + "\n- ".join(issues)) if issues else ""
    edit = llm.generate(
        EDITOR_SYSTEM.format(site=site, voice=voice),
        "Brief:\n" + _brief(topic) + fix + "\n\nDraft JSON:\n" + article.model_dump_json(indent=1),
        EditResult,
    )
    left = quality.lint(edit.article, int(topic.get("items", 20)), post_format(topic))
    if left:
        edit.article.review_notes.extend(f"Quality check: {x}" for x in left)
        print(f"  {len(left)} quality issues remain (noted for review)")
    d = Draft(topic_id=topic["id"], article=edit.article, edit_summary=edit.changes_summary, created_at=store.now_iso())
    store.save_draft(d)
    store.mark(topic["id"], drafted_at=d.created_at, slug=d.article.slug)
    return d


def ideas(count: int) -> TopicIdeas:
    existing = [t["title"] for t in store.load_calendar()]
    prompt = (
        f"Today is {date.today().isoformat()}. Propose {count} new article topics for the next 4 months.\n"
        "Mix: gift guides by recipient or trend, room and style decor ideas, seasonal decor timed 45-90 days before each US event, "
        "budget roundups. Use the title pattern number + keyword + benefit where it fits.\n"
        f"Categories available: gift-guides, home-decor, seasonal-decor, entertaining, printables.\n"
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
