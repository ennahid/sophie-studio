"""Free-license stock photos from Pexels (https://www.pexels.com/license/), credited in each caption."""
from __future__ import annotations

import io
import re
import sys
import tempfile
from pathlib import Path

import requests

from . import store
from .config import settings

API = "https://api.pexels.com/v1/search"


def _search(query: str, used: set[int], orientation: str = "landscape") -> dict | None:
    r = requests.get(
        API,
        params={"query": query, "orientation": orientation, "size": "large", "per_page": 15},
        headers={"Authorization": settings.pexels_key},
        timeout=30,
    )
    r.raise_for_status()
    for p in r.json().get("photos", []):
        if p["id"] not in used:
            return p
    return None


def _one(wp, q: str, used: set[int], name: str, orientation: str, alt_hint: str = "") -> dict | None:
    try:
        p = _search(q, used, orientation)
        if not p:
            return None
        img = requests.get(p["src"]["large2x"] if orientation == "landscape" else p["src"]["portrait"], timeout=60)
        img.raise_for_status()
        alt = (alt_hint or p.get("alt") or q).strip()[:120]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / (re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") + ".jpg")
            path.write_bytes(img.content)
            up = wp.upload(path, alt=alt)
        credit = (f'Photo: <a href="{p["photographer_url"]}" rel="nofollow noopener" target="_blank">{p["photographer"]}</a> '
                  f'on <a href="{p["url"]}" rel="nofollow noopener" target="_blank">Pexels</a>')
        wp.set_caption(up["id"], credit)
        used.add(p["id"])
        return {"id": up["id"], "url": up["source_url"], "alt": alt, "credit": credit, "pexels_id": p["id"]}
    except (requests.RequestException, RuntimeError) as e:
        print(f"    photo failed for '{q}': {e}", file=sys.stderr)
        return None


def _used() -> tuple[dict, set[int]]:
    state = store.load_state()
    return state, set(state.setdefault("photos", {}).setdefault("used_pexels_ids", []))


def _save_used(state: dict, used: set[int]) -> None:
    state["photos"]["used_pexels_ids"] = sorted(used)
    store.save_state(state)


def fetch_and_upload(wp, queries: list[str], slug: str, want: int = 3, orientation: str = "landscape") -> list[dict]:
    """Find `want` unused photos for the queries, upload them to WordPress, return media info for the post."""
    if not settings.pexels_key:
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
    if not settings.pexels_key:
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
    if not settings.pexels_key:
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
