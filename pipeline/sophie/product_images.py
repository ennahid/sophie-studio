"""Product photos on product cards, only from sources you have the rights to.

Store photos can't be copied: Amazon only allows its images
through the Creators API (10+ qualifying sales in 30 days), hotlinked and never re-hosted. So a card gets
a photo only when a content/products.yaml item has:

    image: photos/products/brass-lantern.jpg   # file under data/ (or a direct https URL to a file you may use)
    image_credit: "Photo: our own"

Each photo is uploaded to WordPress once and reused (state["product_images"]). Without both fields the
card stays text-only.
"""
from __future__ import annotations

import re
import sys
import tempfile
from pathlib import Path

import requests

from . import store
from .config import DATA


def _local_or_download(src: str, tmp: Path, item_id: str) -> Path:
    if src.startswith(("http://", "https://")):
        r = requests.get(src, timeout=60)
        r.raise_for_status()
        ext = Path(src.split("?")[0]).suffix.lower() or ".jpg"
        path = tmp / (re.sub(r"[^a-z0-9]+", "-", item_id.lower()).strip("-") + ext)
        path.write_bytes(r.content)
        return path
    path = (DATA / src).resolve()
    if not path.is_file() or DATA.resolve() not in path.parents:
        raise FileNotFoundError(f"{src} (looked in {DATA})")
    return path


def ensure_uploaded(wp, picks: list, catalog: dict[str, dict]) -> tuple[dict[str, dict], list[str]]:
    """Upload photos for the catalog items these picks use. Returns ({catalog_id: media}, notes)."""
    state = store.load_state()
    done: dict[str, dict] = state.setdefault("product_images", {})
    out: dict[str, dict] = {}
    notes: list[str] = []
    for pick in picks:
        item = catalog.get(pick.catalog_id or "")
        if not item or not item.get("image"):
            continue
        cid = item["id"]
        credit = (item.get("image_credit") or "").strip()
        if not credit:
            notes.append(f"products.yaml '{cid}' has an image but no image_credit, so the card shows no photo.")
            continue
        key = f"{cid}|{item['image']}"
        if key not in done:
            try:
                with tempfile.TemporaryDirectory() as tmp:
                    path = _local_or_download(item["image"], Path(tmp), cid)
                    from .photos import shrink
                    small = Path(tmp) / (path.stem + "-web.jpg")
                    small.write_bytes(shrink(path.read_bytes()))
                    path = small
                    up = wp.upload(path, alt=item.get("name") or pick.name)
                wp.set_caption(up["id"], credit)
                done[key] = {"id": up["id"], "url": up["source_url"], "credit": credit}
            except (OSError, requests.RequestException, RuntimeError) as e:
                print(f"    product photo for '{cid}' failed: {e}", file=sys.stderr)
                notes.append(f"Product photo for '{cid}' could not be added: {e}")
                continue
        out[cid] = {**done[key], "alt": item.get("name") or pick.name, "credit": credit}
    store.save_state(state)
    return out, notes
