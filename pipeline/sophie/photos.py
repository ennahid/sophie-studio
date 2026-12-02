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


def _pixabay(query: str, used: set[str], orientation: str) -> dict | None:
    r = requests.get(PIXABAY, timeout=30, params={
        "key": settings.pixabay_key, "q": query[:100], "image_type": "photo", "safesearch": "true", "per_page": 20,
        "orientation": "horizontal" if orientation == "landscape" else "vertical", "min_width": 1000,
    })
    r.raise_for_status()
    for h in r.json().get("hits", []):
        pid = f"pb{h['id']}"
        if pid not in used:
            return {"id": pid, "src": h["largeImageURL"], "alt": (h.get("tags") or "").replace(",", ""),
                    "author": h["user"], "author_url": f"https://pixabay.com/users/{h['user']}-{h['user_id']}/",
                    "page": h["pageURL"], "site": "Pixabay"}
    return None


def _search(query: str, used: set[str], orientation: str = "landscape") -> dict | None:
    return (_pexels if settings.pexels_key else _pixabay)(query, used, orientation)


def _one(wp, q: str, used: set[str], name: str, orientation: str, alt_hint: str = "") -> dict | None:
    try:
        p = _search(q, used, orientation)
        if not p:
            return None
        img = requests.get(p["src"], timeout=60)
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
        m = _one(wp, q, used, f"{slug}-{len(media) + 1}", orientation)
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
        if s.photo_query.strip():
            m = _one(wp, s.photo_query, used, f"{slug}-idea-{i + 1}", "portrait", alt_hint=re.sub(r"^\d+\.\s*", "", s.heading))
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
            m = _one(wp, q, used, f"{slug}-pick-{n}", "landscape", alt_hint=pick.name)
            if m:
                # Plain-text credit for the card caption (the media library keeps the linked one).
                m["credit"] = re.sub(r"<[^>]+>", "", m["credit"])
                out[n] = m
    _save_used(state, used)
    return out
