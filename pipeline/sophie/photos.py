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


def _search(query: str, used: set[int]) -> dict | None:
    r = requests.get(
        API,
        params={"query": query, "orientation": "landscape", "size": "large", "per_page": 15},
        headers={"Authorization": settings.pexels_key},
        timeout=30,
    )
    r.raise_for_status()
    for p in r.json().get("photos", []):
        if p["id"] not in used:
            return p
    return None


def fetch_and_upload(wp, queries: list[str], slug: str, want: int = 3) -> list[dict]:
    """Find `want` unused photos for the queries, upload them to WordPress, return media info for the post."""
    if not settings.pexels_key:
        return []
    state = store.load_state()
    used = set(state.setdefault("photos", {}).setdefault("used_pexels_ids", []))
    media: list[dict] = []
    for q in (queries or [])[: want + 2]:
        if len(media) >= want:
            break
        try:
            p = _search(q, used)
            if not p:
                continue
            img = requests.get(p["src"]["large2x"], timeout=60)
            img.raise_for_status()
            alt = (p.get("alt") or q).strip()[:120]
            name = re.sub(r"[^a-z0-9]+", "-", f"{slug}-{len(media) + 1}".lower()).strip("-") + ".jpg"
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / name
                path.write_bytes(img.content)
                up = wp.upload(path, alt=alt)
            credit = (f'Photo: <a href="{p["photographer_url"]}" rel="nofollow noopener" target="_blank">{p["photographer"]}</a> '
                      f'on <a href="{p["url"]}" rel="nofollow noopener" target="_blank">Pexels</a>')
            wp.set_caption(up["id"], credit)
            media.append({"id": up["id"], "url": up["source_url"], "alt": alt, "credit": credit, "pexels_id": p["id"]})
            used.add(p["id"])
        except requests.RequestException as e:
            print(f"    photo search failed for '{q}': {e}", file=sys.stderr)
    state["photos"]["used_pexels_ids"] = sorted(used)
    store.save_state(state)
    return media
