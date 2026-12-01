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
)
AI_DISCLOSURE_REVIEWED = "We use AI tools to help research and draft our posts; every post is edited and checked by a person before it goes live."
AI_DISCLOSURE_AUTO = "We use AI tools to help research and write our posts."


def _p(text_html: str, cls: str = "") -> str:
    attrs = f' {{"className":"{cls}"}}' if cls else ""
    cls_attr = f' class="{cls}"' if cls else ""
    return f"<!-- wp:paragraph{attrs} -->\n<p{cls_attr}>{text_html}</p>\n<!-- /wp:paragraph -->"


def _h(text: str, level: int = 2) -> str:
    attrs = "" if level == 2 else f' {{"level":{level}}}'
    return f'<!-- wp:heading{attrs} -->\n<h{level} class="wp-block-heading">{html.escape(text)}</h{level}>\n<!-- /wp:heading -->'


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


def _image(m: dict) -> str:
    return (
        f'<!-- wp:image {{"id":{m["id"]},"sizeSlug":"large","linkDestination":"none"}} -->\n'
        f'<figure class="wp-block-image size-large"><img src="{html.escape(m["url"])}" alt="{html.escape(m["alt"])}" '
        f'class="wp-image-{m["id"]}"/><figcaption class="wp-element-caption">{m["credit"]}</figcaption></figure>\n'
        "<!-- /wp:image -->"
    )


def catalog_by_id() -> dict[str, dict]:
    return {c["id"]: c for c in store.load_catalog() if c.get("id")}


def _product_photo(m: dict, href: str) -> str:
    return (
        f'<figure class="sophie-product-photo"><a href="{html.escape(href)}" target="_blank" rel="sponsored nofollow noopener">'
        f'<img src="{html.escape(m["url"])}" alt="{html.escape(m["alt"])}" loading="lazy"/></a>'
        f'<figcaption>{html.escape(m["credit"])}</figcaption></figure>'
    )


def _pin_attrs(description: str) -> str:
    return f' data-pin-description="{html.escape(description[:480])}"'


def _idea_image(m: dict, pin_desc: str) -> str:
    # Plain HTML (not a core image block) so the Pinterest attributes survive the block editor.
    return (
        '<!-- wp:html -->\n<figure class="sophie-idea-photo">'
        f'<img src="{html.escape(m["url"])}" alt="{html.escape(m["alt"])}" loading="lazy"{_pin_attrs(pin_desc)}/>'
        f'<figcaption>{m["credit"]}</figcaption></figure>\n<!-- /wp:html -->'
    )


def _get_the_look(picks: list, catalog: dict, start: int) -> tuple[str, int, set[str], int]:
    """Compact 'Get the look' list for ideas posts. Returns (html, generic_count, stores_without_id, n)."""
    items, generic, missing = [], 0, set()
    for pick in picks:
        url, is_aff, specific = links.resolve(pick, catalog)
        if not is_aff:
            missing.add(pick.store)
        if not specific:
            generic += 1
        store_name = "Etsy" if pick.store == "etsy" else "Amazon"
        items.append(
            f'<li><a href="{html.escape(url)}" target="_blank" rel="sponsored nofollow noopener">{html.escape(pick.name)}</a>'
            f' <span class="sophie-store">({store_name})</span>'
            + (f": {html.escape(pick.why)}" if pick.why else "") + "</li>"
        )
    block = ('<!-- wp:html -->\n<div class="sophie-look"><p class="sophie-look-h">Get the look</p><ul>'
             + "".join(items) + "</ul></div>\n<!-- /wp:html -->")
    return block, generic, missing, len(picks)


def render(d: Draft, *, review: bool = True, fmt: str = "picks") -> tuple[str, list[str]]:
    """Returns (post_content, review_notes). With review=False nothing needs a human: no [[...]] markers."""
    a: Article = d.article
    catalog = catalog_by_id()
    amazon_names = {p.name.strip().lower() for sec in a.sections for p in sec.products if p.store == "amazon"}
    inline = [] if fmt == "ideas" else list(d.media[1:])  # media[0] is the featured image
    disclosure = AFFILIATE_DISCLOSURE + (AI_DISCLOSURE_REVIEWED if review else AI_DISCLOSURE_AUTO)
    blocks: list[str] = [_p(html.escape(disclosure), "sophie-disclosure")]

    blocks += markdown_blocks(a.intro_md)
    if a.top_picks_md.strip():
        blocks.append('<!-- wp:group {"className":"sophie-top-picks"} -->\n<div class="wp-block-group sophie-top-picks">')
        blocks.append(_h("Our top picks", 3))
        blocks += markdown_blocks(a.top_picks_md)
        blocks.append("</div>\n<!-- /wp:group -->")
    if a.comparison:
        rows = "".join(
            f"<tr><td>{html.escape(r.pick)}</td><td>{html.escape(r.best_for)}</td><td>{"See Amazon" if r.pick.strip().lower() in amazon_names else html.escape(r.price)}</td><td>{html.escape(r.standout)}</td></tr>"
            for r in a.comparison
        )
        blocks.append(
            '<!-- wp:table {"className":"sophie-compare"} -->\n<figure class="wp-block-table sophie-compare"><table>'
            "<thead><tr><th>Pick</th><th>Best for</th><th>Price (approx.)</th><th>Why it stands out</th></tr></thead>"
            f"<tbody>{rows}</tbody></table><figcaption class=\"wp-element-caption\">Quick comparison</figcaption></figure>\n<!-- /wp:table -->"
        )
    if inline:
        blocks.append(_image(inline.pop(0)))

    n = 0
    missing_ids: set[str] = set()
    generic = 0
    mid = len(a.sections) // 2
    for i, s in enumerate(a.sections):
        if i == mid and a.editors_take_md.strip():
            blocks.append('<!-- wp:group {"className":"sophie-editors-take"} -->\n<div class="wp-block-group sophie-editors-take">')
            blocks.append(_h("Editor's take", 3))
            blocks += markdown_blocks(a.editors_take_md)
            blocks.append("</div>\n<!-- /wp:group -->")
            if inline:
                blocks.append(_image(inline.pop(0)))
        blocks.append(_h(s.heading))
        if fmt == "ideas":
            photo = d.section_media.get(i)
            if photo:
                blocks.append(_idea_image(photo, f"{s.heading.split('. ', 1)[-1]} | {a.title}"))
            blocks += markdown_blocks(s.body_md)
            if s.products:
                block, g, miss, k = _get_the_look(s.products, catalog, n)
                blocks.append(block)
                generic += g
                missing_ids |= miss
                n += k
            continue
        blocks += markdown_blocks(s.body_md)
        for pick in s.products:
            n += 1
            url, is_aff, specific = links.resolve(pick, catalog)
            if not is_aff:
                missing_ids.add(pick.store)
            if not specific:
                generic += 1
            # Amazon only allows prices that come from its API (with a timestamp), so Amazon cards show none.
            price = (f'<span class="sophie-price">{html.escape(pick.price_hint)} (approx.)</span>'
                     if pick.price_hint and pick.store != "amazon" else "")
            store_name = "Etsy" if pick.store == "etsy" else "Amazon"
            photo = d.product_media.get(pick.catalog_id or "")
            card = (
                '<div class="sophie-product' + (' has-photo' if photo else '') + '">'
                + (_product_photo(photo, url) if photo else "")
                + f"<h3>{n}. {html.escape(pick.name)}</h3>"
                f"<p>{html.escape(pick.why)}</p>"
                + (f'<p class="sophie-skip"><strong>The catch:</strong> {html.escape(pick.skip_if)}</p>' if pick.skip_if else "")
                + 
                f'<p><a class="sophie-btn" href="{html.escape(url)}" target="_blank" rel="sponsored nofollow noopener">'
                f"Shop on {store_name}</a>{price}</p>"
                "</div>"
            )
            blocks.append(f"<!-- wp:html -->\n{card}\n<!-- /wp:html -->")

    for m in inline:
        blocks.append(_image(m))
    blocks += markdown_blocks(a.closing_md)

    if a.faq:
        blocks.append(_h("FAQ"))
        for f in a.faq:
            blocks.append(_h(f.q, 3))
            blocks += markdown_blocks(f.a)

    notes = list(a.review_notes)
    if missing_ids:
        notes.append(f"No affiliate ID set yet for: {', '.join(sorted(missing_ids))}. Links are plain until you add the ID to .env and re-push.")
    if generic:
        notes.append(f"{generic} of {n} product links are store searches. Swap the best ones for specific listings (add them to content/products.yaml).")
    if review and notes:
        items = "".join(f"<li>{html.escape(x)}</li>" for x in notes)
        blocks.append(
            '<!-- wp:html -->\n<div class="sophie-review"><strong>[[REVIEW CHECKLIST: delete this box when done]]</strong>'
            f"<ul>{items}</ul></div>\n<!-- /wp:html -->"
        )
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
    out += ["---", "Top picks:", a.top_picks_md, "", "Editor's take:", a.editors_take_md, ""]
    out += ["Photo searches:"] + [f"- {p}" for p in a.photo_queries]
    out += ["Verify:"] + [f"- {r}" for r in a.review_notes]
    return "\n".join(out)
