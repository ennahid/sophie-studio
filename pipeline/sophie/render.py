"""Turn a draft into WordPress block content: disclosures, review markers, product cards, FAQ."""
from __future__ import annotations

import html
import re

import markdown as md

from . import links, store
from .models import Article, Draft

AFFILIATE_DISCLOSURE = (
    "This post contains affiliate links. If you buy through them, we may earn a small commission at no extra cost "
    "to you. As an Amazon Associate we earn from qualifying purchases. "
    "We use AI tools to help research and draft our posts; every post is edited and checked by a person before it goes live."
)


def _p(text_html: str, cls: str = "") -> str:
    attrs = f' {{"className":"{cls}"}}' if cls else ""
    cls_attr = f' class="{cls}"' if cls else ""
    return f"<!-- wp:paragraph{attrs} -->\n<p{cls_attr}>{text_html}</p>\n<!-- /wp:paragraph -->"


def _h(text: str, level: int = 2) -> str:
    attrs = "" if level == 2 else f' {{"level":{level}}}'
    return f'<!-- wp:heading{attrs} -->\n<h{level} class="wp-block-heading">{html.escape(text)}</h{level}>\n<!-- /wp:heading -->'


def _review(label: str, text: str) -> str:
    return _p(f"<strong>[[{html.escape(label)}: {html.escape(text)}]]</strong>", "sophie-review")


def markdown_blocks(text: str) -> list[str]:
    """Convert markdown to a list of core blocks (paragraphs, lists, quotes, sub-headings)."""
    out = []
    for chunk in re.split(r"\n\s*\n", (text or "").strip()):
        if not chunk.strip():
            continue
        h = md.markdown(chunk.strip()).strip()
        if h.startswith("<p>"):
            out.append(_p(h[3:-4]))
        elif h.startswith("<ul>") or h.startswith("<ol>"):
            ordered = h.startswith("<ol>")
            attrs = ' {"ordered":true}' if ordered else ""
            tag = "ol" if ordered else "ul"
            h = h.replace(f"<{tag}>", f'<{tag} class="wp-block-list">', 1)
            out.append(f"<!-- wp:list{attrs} -->\n{h}\n<!-- /wp:list -->")
        elif h.startswith("<blockquote>"):
            out.append(f'<!-- wp:quote -->\n<blockquote class="wp-block-quote">{h[12:-13]}</blockquote>\n<!-- /wp:quote -->')
        elif re.match(r"<h[3-6]>", h):
            level = int(h[2])
            out.append(_h(re.sub(r"<[^>]+>", "", h), level))
        else:
            out.append(f"<!-- wp:html -->\n{h}\n<!-- /wp:html -->")
    return out


def render(d: Draft) -> tuple[str, list[str]]:
    """Returns (post_content, extra_review_notes)."""
    a: Article = d.article
    catalog = {c["id"]: c for c in store.load_catalog() if c.get("id")}
    notes: list[str] = []
    blocks: list[str] = [_p(html.escape(AFFILIATE_DISCLOSURE), "sophie-disclosure")]

    blocks += markdown_blocks(a.intro_md)
    takes = list(a.your_take_prompts)
    photos = list(a.photo_slots)
    if takes:
        blocks.append(_review("YOUR TAKE", takes.pop(0)))
    if photos:
        blocks.append(_review("ADD PHOTO", photos.pop(0)))

    n = 0
    missing_ids: set[str] = set()
    generic = 0
    for i, s in enumerate(a.sections):
        blocks.append(_h(s.heading))
        blocks += markdown_blocks(s.body_md)
        for pick in s.products:
            n += 1
            url, is_aff, specific = links.resolve(pick, catalog)
            if not is_aff:
                missing_ids.add(pick.store)
            if not specific:
                generic += 1
            price = f'<span class="sophie-price">{html.escape(pick.price_hint)} (approx.)</span>' if pick.price_hint else ""
            store_name = "Etsy" if pick.store == "etsy" else "Amazon"
            card = (
                '<div class="sophie-product">'
                f"<h3>{n}. {html.escape(pick.name)}</h3>"
                f"<p>{html.escape(pick.why)}</p>"
                f'<p><a class="sophie-btn" href="{html.escape(url)}" target="_blank" rel="sponsored nofollow noopener">'
                f"Shop on {store_name}</a>{price}</p>"
                "</div>"
            )
            blocks.append(f"<!-- wp:html -->\n{card}\n<!-- /wp:html -->")
        # Spread the remaining owner prompts and photo slots through the post
        if i == len(a.sections) // 2 and takes:
            blocks.append(_review("YOUR TAKE", takes.pop(0)))
        if i == len(a.sections) // 3 and photos:
            blocks.append(_review("ADD PHOTO", photos.pop(0)))

    for t in takes:
        blocks.append(_review("YOUR TAKE", t))
    for ph in photos:
        blocks.append(_review("ADD PHOTO", ph))

    blocks += markdown_blocks(a.closing_md)

    if a.faq:
        blocks.append(_h("FAQ"))
        for f in a.faq:
            blocks.append(_h(f.q, 3))
            blocks += markdown_blocks(f.a)

    if a.review_notes or missing_ids or generic:
        checklist = list(a.review_notes)
        if missing_ids:
            checklist.append(f"No affiliate ID set yet for: {', '.join(sorted(missing_ids))}. Links are plain until you add the ID to .env and re-push.")
        if generic:
            checklist.append(f"{generic} of {n} product links are store searches. Swap the best ones for specific listings (add them to content/products.yaml).")
        items = "".join(f"<li>{html.escape(x)}</li>" for x in checklist)
        blocks.append(
            '<!-- wp:html -->\n<div class="sophie-review"><strong>[[REVIEW CHECKLIST: delete this box when done]]</strong>'
            f"<ul>{items}</ul></div>\n<!-- /wp:html -->"
        )
        notes = checklist

    return "\n\n".join(blocks), notes


def to_markdown(d: Draft) -> str:
    """Human-readable copy for reading or running a humanizer outside WordPress."""
    a = d.article
    out = [f"# {a.title}", "", f"> slug: {a.slug} | keyword: {a.focus_keyword}", f"> meta: {a.meta_description}", "", a.intro_md, ""]
    for s in a.sections:
        out += [f"## {s.heading}", "", s.body_md, ""]
        for p in s.products:
            out += [f"- **{p.name}** ({p.store}, {p.price_hint or 'price n/a'}): {p.why}"]
        out.append("")
    out += [a.closing_md, "", "## FAQ", ""]
    for f in a.faq:
        out += [f"**{f.q}**", "", f.a, ""]
    out += ["---", "Owner prompts:"] + [f"- {t}" for t in a.your_take_prompts]
    out += ["Photos:"] + [f"- {p}" for p in a.photo_slots]
    out += ["Verify:"] + [f"- {r}" for r in a.review_notes]
    return "\n".join(out)
