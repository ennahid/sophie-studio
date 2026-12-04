"""Free-license stock photos, credited in each caption: Pixabay (https://pixabay.com/service/license-summary/)
or Pexels (https://www.pexels.com/license/), whichever key is set (Pexels wins if both).
Pixabay asks for images to be downloaded to your own server, not hotlinked; this module does that."""
from __future__ import annotations

import io
import re
import sys
import tempfile
from pathlib import Path

import requests
from PIL import Image

MAX_PX = 1200  # longest side; WordPress makes the smaller sizes phones load from this


def shrink(data: bytes, max_px: int = MAX_PX, quality: int = 82) -> bytes:
    """Resize to at most max_px on the longest side and re-save as a progressive JPEG."""
    im = Image.open(io.BytesIO(data)).convert("RGB")
    im.thumbnail((max_px, max_px), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=quality, optimize=True, progressive=True)
    return buf.getvalue()

from . import store
from .config import settings

API = "https://api.pexels.com/v1/search"
PIXABAY = "https://pixabay.com/api/"
UA = {"User-Agent": "Mozilla/5.0 (compatible; sophie-pipeline/1.0)"}  # Pixabay answers 403 to the default requests UA


def _pexels(query: str, used: set[str], orientation: str) -> dict | None:
    r = requests.get(
        API,
        params={"query": query, "orientation": orientation, "size": "large", "per_page": 15},
        headers={"Authorization": settings.pexels_key},
        timeout=30,
    )
    r.raise_for_status()
    for p in r.json().get("photos", []):
        if str(p["id"]) not in used:
            return {"id": str(p["id"]), "src": p["src"]["large2x"] if orientation == "landscape" else p["src"]["portrait"],
                    "alt": p.get("alt") or "", "author": p["photographer"], "author_url": p["photographer_url"],
                    "page": p["url"], "site": "Pexels"}
    return None


_STOP = {"a", "an", "and", "the", "of", "on", "in", "with", "for", "to", "at", "by", "set", "cozy", "photo",
         "styled", "small", "large", "big", "little", "modern", "cute", "pretty", "simple", "home", "decor"}
_PEOPLE = {"woman", "women", "man", "men", "girl", "boy", "person", "people", "portrait", "model", "child",
           "children", "kid", "baby", "face", "lady", "female", "male", "beauty", "fashion"}


# Words that mean something else on their own ("cream" -> ice cream, "case" -> suitcase); never searched alone.
_AMBIGUOUS = {"cream", "light", "lights", "case", "list", "box", "mask", "art", "dish", "table", "glasses", "set", "board",
              "cup", "game", "tray", "frame", "frames", "wall", "room", "plant", "bulb", "gift"}


def _words(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z]+", text.lower()) if w not in _STOP and len(w) > 2]


def _stem(w: str) -> str:
    return w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w


def _relevance(query: str, tags: str) -> float:
    """How well a Pixabay hit's tags match the query. The last word is the thing itself ("hand cream",
    "boot tray"): a hit whose tags never mention it scores 0 and is skipped. People shots lose points
    unless the query asks for them, because Pixabay ranks models and portraits high for almost anything."""
    q = _words(query)
    if not q:
        return 1.0
    raw = re.findall(r"[a-z]+", tags.lower())
    tag_words = set(raw) | {_stem(w) for w in raw}
    tag_text = " " + " ".join(re.findall(r"[a-z]+", tags.lower())) + " "
    head = _stem(q[-1])
    if head not in tag_words and q[-1] not in tag_words:
        return 0.0
    score = 2.0 + sum(1 for w in q[:-1] if _stem(w) in tag_words)
    if len(q) >= 2 and f" {q[-2]} {q[-1]} " in tag_text:
        score += 2  # exact two-word tag such as "hand cream"
    if (tag_words & _PEOPLE) and not (set(q) & _PEOPLE):
        score -= 2.5
    return score


# Photos that rendered with glitch bars or were flagged in manual review. Transparent PNG cutouts
# are the usual cause, so those are skipped as well.
_BLOCKED = {960976, 2783768, 2988755, 2767938, 3442043, 2498418, 1595087, 4237842, 2906749, 1106237,
            2828213, 2907130, 3282513, 2726674, 10152814, 3188123}


def _usable(h: dict) -> bool:
    return h.get("id") not in _BLOCKED and not str(h.get("largeImageURL", "")).lower().endswith(".png")


def _pixabay_hits(query: str, orientation: str) -> list[dict]:
    r = requests.get(PIXABAY, timeout=30, headers=UA, params={
        "key": settings.pixabay_key, "q": query[:100], "image_type": "photo", "safesearch": "true", "per_page": 50,
        "orientation": "horizontal" if orientation == "landscape" else "vertical", "min_width": 1000,
    })
    r.raise_for_status()
    return [h for h in r.json().get("hits", []) if _usable(h)]


def _pixabay(query: str, used: set[str], orientation: str) -> dict | None:
    """Best unused hit by tag relevance. Tries the full query, then shorter tails of it ("chunky knit throw"
    -> "knit throw" -> "throw"); returns None rather than a photo of the wrong thing."""
    words = _words(query)
    tries = [query] + [" ".join(words[i:]) for i in range(1, len(words))] if words else [query]
    tries = [q for q in tries if len(q.split()) > 1 or q not in _AMBIGUOUS]
    seen: set[str] = set()
    for q in tries:
        if not q or q in seen:
            continue
        seen.add(q)
        best, best_score = None, 0.0
        for h in _pixabay_hits(q, orientation):
            pid = f"pb{h['id']}"
            if pid in used:
                continue
            sc = _relevance(query if q == query else q, h.get("tags") or "")
            if sc > best_score:
                best, best_score = h, sc
        need = 3.0 if len(_words(q)) > 1 else 2.0  # multi-word: the item plus at least one describing word
        if best is not None and best_score >= need:
            h = best
            return {"id": f"pb{h['id']}", "src": h["largeImageURL"], "alt": (h.get("tags") or "").replace(",", ""),
                    "author": h["user"], "author_url": f"https://pixabay.com/users/{h['user']}-{h['user_id']}/",
                    "page": h["pageURL"], "site": "Pixabay"}
    return None


def _pixabay_by_id(pid: str) -> dict | None:
    r = requests.get(PIXABAY, timeout=30, headers=UA, params={"key": settings.pixabay_key, "id": pid.removeprefix("pb")})
    r.raise_for_status()
    hits = r.json().get("hits", [])
    if not hits:
        return None
    h = hits[0]
    return {"id": f"pb{h['id']}", "src": h["largeImageURL"], "alt": (h.get("tags") or "").replace(",", ""),
            "author": h["user"], "author_url": f"https://pixabay.com/users/{h['user']}-{h['user_id']}/",
            "page": h["pageURL"], "site": "Pixabay"}


def _search(query: str, used: set[str], orientation: str = "landscape") -> dict | None:
    return (_pexels if settings.pexels_key else _pixabay)(query, used, orientation)


def _one(wp, q: str, used: set[str], name: str, orientation: str, alt_hint: str = "", pin: str = "") -> dict | None:
    """pin: a hand-picked Pixabay id ("pb123" or the page URL's number) that skips the search."""
    try:
        p = _pixabay_by_id(pin) if pin and settings.pixabay_key else _search(q, used, orientation)
        if not p:
            return None
        img = requests.get(p["src"], timeout=60, headers=UA)
        img.raise_for_status()
        alt = (alt_hint or p.get("alt") or q).strip()[:120]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / (re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") + ".jpg")
            path.write_bytes(shrink(img.content))
            up = wp.upload(path, alt=alt)
        credit = (f'Photo: <a href="{p["author_url"]}" rel="nofollow noopener" target="_blank">{p["author"]}</a> '
                  f'on <a href="{p["page"]}" rel="nofollow noopener" target="_blank">{p["site"]}</a>')
        wp.set_caption(up["id"], credit)
        used.add(p["id"])
        return {"id": up["id"], "url": up["source_url"], "alt": alt, "credit": credit, "stock_id": p["id"]}
    except (requests.RequestException, RuntimeError) as e:
        print(f"    photo failed for '{q}': {e}", file=sys.stderr)
        return None


def _used() -> tuple[dict, set[str]]:
    state = store.load_state()
    return state, {str(x) for x in state.setdefault("photos", {}).setdefault("used_pexels_ids", [])}


def _save_used(state: dict, used: set[str]) -> None:
    state["photos"]["used_pexels_ids"] = sorted(used)
    store.save_state(state)


def fetch_and_upload(wp, queries: list[str], slug: str, want: int = 3, orientation: str = "landscape") -> list[dict]:
    """Find `want` unused photos for the queries, upload them to WordPress, return media info for the post."""
    if not settings.stock_key:
        return []
    state, used = _used()
    media: list[dict] = []
    for q in (queries or [])[: want + 2]:
        if len(media) >= want:
            break
        pin = q.strip() if re.fullmatch(r"pb\d+", q.strip()) else ""  # a hand-picked Pixabay id instead of a search
        m = _one(wp, q, used, f"{slug}-{len(media) + 1}", orientation, pin=pin)
        if m:
            media.append(m)
    _save_used(state, used)
    return media


def fetch_for_sections(wp, sections: list, slug: str) -> dict[int, dict]:
    """Ideas posts: one vertical photo per idea, found from its photo_query. Ideas without a match get none."""
    if not settings.stock_key:
        return {}
    state, used = _used()
    out: dict[int, dict] = {}
    for i, s in enumerate(sections):
        pin = s.photo_id.strip()
        if pin.lower() != "none" and (s.photo_query.strip() or pin):
            m = _one(wp, s.photo_query, used, f"{slug}-idea-{i + 1}", "portrait",
                     alt_hint=re.sub(r"^\d+\.\s*", "", s.heading), pin=pin)
            if m:
                out[i] = m
    _save_used(state, used)
    return out


def fetch_for_picks(wp, sections: list, slug: str) -> dict[int, dict]:
    """Product cards: a free Pexels photo of each kind of item (not the exact listing), keyed by card number."""
    if not settings.stock_key:
        return {}
    state, used = _used()
    out: dict[int, dict] = {}
    n = 0
    for s in sections:
        for pick in s.products:
            n += 1
            q = (pick.photo_query or pick.name).strip()
            pin = pick.photo_id.strip()
            if pin.lower() == "none":
                continue
            m = _one(wp, q, used, f"{slug}-pick-{n}", "landscape", alt_hint=pick.name, pin=pin)
            if m:
                # Plain-text credit for the card caption (the media library keeps the linked one).
                m["credit"] = re.sub(r"<[^>]+>", "", m["credit"])
                out[n] = m
    _save_used(state, used)
    return out
