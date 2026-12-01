"""Free, local checks for low-effort writing. Findings go to the editor pass (no extra API call)."""
from __future__ import annotations

import hashlib
import re

from .models import Article

BANNED = [
    "delve", "elevate", "unleash", "embark", "tapestry", "testament", "nestled", "realm", "game-changer",
    "game changer", "curated", "seamless", "effortless", "look no further", "whether you're", "whether you are",
    "in today's", "it's important to note", "in conclusion", "perfect for any occasion", "a must-have",
]

# Structures rotate by topic so the site doesn't read like one template repeated.
STRUCTURES = [
    "Group the picks by price tier (under $25, $25-$50, $50-$100, splurge).",
    "Group the picks by the recipient's personality (the homebody, the host, the minimalist, the sentimental one, the trend-lover).",
    "Group the picks by where they'll be used (bedroom, kitchen and table, living room, on the go).",
    "Group the picks by style (classic, modern, boho, playful) and say which style each section suits.",
    "Group the picks by the problem they solve or the moment they're for (last-minute, long-distance, just-because, big milestone).",
]
OPENERS = [
    "Open with a specific, relatable scenario the reader is in right now.",
    "Open with a blunt opinion about what most lists in this category get wrong.",
    "Open with the single most useful tip for this category, then the list.",
    "Open with the common mistake people make when shopping this category.",
]


IDEA_ORDERS = [
    "Order the ideas from easiest weekend project to biggest commitment.",
    "Order the ideas from cheapest to most expensive to pull off.",
    "Order the ideas by room zone (entry, walls, furniture, textiles, table and shelves, lighting).",
    "Start with the 3 strongest ideas, then the rest in any order that varies the look from one idea to the next.",
]


def variation(topic_id: str, fmt: str = "picks") -> str:
    h = int(hashlib.sha1(topic_id.encode()).hexdigest(), 16)
    order = IDEA_ORDERS[h % len(IDEA_ORDERS)] if fmt == "ideas" else STRUCTURES[h % len(STRUCTURES)]
    return f"Structure for this post: {order} {OPENERS[(h // 7) % len(OPENERS)]}"


def _parts(a: Article) -> list[str]:
    parts = [a.title, a.intro_md, a.top_picks_md, a.editors_take_md, a.closing_md]
    for s in a.sections:
        parts += [s.heading, s.body_md] + [p.why + " " + p.skip_if for p in s.products]
    parts += [f.q + " " + f.a for f in a.faq]
    return parts


def _text(a: Article) -> str:
    return "\n\n".join(_parts(a))


def lint(a: Article, target_items: int, fmt: str = "picks") -> list[str]:
    issues: list[str] = []
    text = _text(a)
    low = text.lower()
    hits = sorted({w for w in BANNED if w in low})
    if hits:
        issues.append(f"Banned phrases used: {', '.join(hits)}.")
    dashes = text.count("—")
    if dashes:
        issues.append(f"{dashes} em-dashes; rewrite those sentences without them.")
    picks = [p for s in a.sections for p in s.products]
    openers: dict[str, int] = {}
    for p in picks:
        key = " ".join(re.findall(r"[a-z']+", p.why.lower())[:2])
        openers[key] = openers.get(key, 0) + 1
    repeats = [k for k, v in openers.items() if v > 1 and k]
    if repeats:
        issues.append(f"Several product blurbs start the same way ({', '.join(repeats[:5])}); vary them.")
    if fmt == "ideas":
        if len(a.sections) < int(target_items * 0.8):
            issues.append(f"Only {len(a.sections)} ideas; the brief asks for about {target_items}.")
        no_photo = sum(1 for s in a.sections if not s.photo_query.strip())
        if no_photo:
            issues.append(f"{no_photo} ideas have no photo_query; every idea needs one.")
        thin = [s.heading for s in a.sections if len(s.body_md.split()) < 60]
        if thin:
            issues.append(f"{len(thin)} ideas are under 60 words, e.g. '{thin[0]}'; give each 70-110 words.")
        bare = sum(1 for s in a.sections if not s.products)
        if bare > len(a.sections) // 4:
            issues.append(f"{bare} ideas have no get-the-look products; give most ideas 1-3.")
    else:
        if len(picks) < int(target_items * 0.8):
            issues.append(f"Only {len(picks)} picks; the brief asks for about {target_items}.")
        missing_skip = sum(1 for p in picks if not p.skip_if.strip())
        if missing_skip:
            issues.append(f"{missing_skip} picks have no skip_if; every pick needs an honest catch.")
        generic = [p.name for p in picks if len(p.why.split()) < 12]
        if generic:
            issues.append(f"{len(generic)} blurbs are too thin (under 12 words), e.g. {generic[0]}.")
    long_paras = [para for part in _parts(a) for para in re.split(r"\n\s*\n", part)
                  if len(re.findall(r"[.!?](\s|$)", para)) > 4]
    if long_paras:
        issues.append(f"{len(long_paras)} paragraphs are longer than 4 sentences; split them for phone reading.")
    if picks:
        etsy = sum(1 for p in picks if p.store == "etsy")
        share = max(etsy, len(picks) - etsy) / len(picks)
        if share > 0.75:
            side = "Etsy" if etsy * 2 > len(picks) else "Amazon"
            issues.append(f"{round(share * 100)}% of picks are {side}; swap some so neither store is over about 70%.")
    if fmt == "picks" and not a.comparison:
        issues.append("The comparison table is empty.")
    return issues
