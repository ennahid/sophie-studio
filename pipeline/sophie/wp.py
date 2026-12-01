"""Minimal WordPress REST client, logged in as the no-publish pipeline user."""
from __future__ import annotations

import mimetypes
from pathlib import Path
from typing import Any

import requests

from .config import settings


class WP:
    def __init__(self) -> None:
        settings.require_wp()
        self.base = settings.wp_url + "/wp-json/wp/v2"
        self.s = requests.Session()
        self.s.auth = (settings.wp_user, settings.wp_app_password)
        self.s.headers["User-Agent"] = "sophie-pipeline/0.1"

    def _req(self, method: str, path: str, **kw: Any) -> Any:
        r = self.s.request(method, self.base + path, timeout=60, **kw)
        if r.status_code >= 400:
            raise RuntimeError(f"WordPress {method} {path} -> {r.status_code}: {r.text[:400]}")
        return r.json()

    def category_ids(self, slugs: list[str]) -> list[int]:
        ids = []
        for slug in slugs:
            found = self._req("GET", "/categories", params={"slug": slug})
            if found:
                ids.append(found[0]["id"])
        return ids

    def upsert_post(self, post_id: int | None, *, title: str, slug: str, content: str, excerpt: str,
                    categories: list[int], meta_description: str, focus_keyword: str, pins_json: str = "",
                    status: str = "pending", featured_media: int | None = None) -> dict:
        body = {
            "title": title,
            "slug": slug,
            "content": content,
            "excerpt": excerpt,
            "status": status,  # "pending" (review mode) or "publish" (AUTO_PUBLISH=true)
            "categories": categories,
            # The mu-plugin applies these on publish (WordPress drops the slug of pending posts from non-publishers)
            "meta": {"sophie_slug": slug, "sophie_meta_description": meta_description, "sophie_focus_keyword": focus_keyword,
                     "sophie_pins": pins_json},
        }
        if featured_media:
            body["featured_media"] = featured_media
        if post_id:
            r = self.s.get(f"{self.base}/posts/{post_id}", params={"context": "edit"}, timeout=60)
            if r.status_code in (401, 403) or (r.ok and r.json().get("status") in ("publish", "future")):
                raise RuntimeError(f"Post {post_id} is already live (or no longer editable by the pipeline); not overwriting it.")
            if r.status_code == 404:
                post_id = None  # deleted in WordPress: create it again
        if post_id:
            return self._req("POST", f"/posts/{post_id}", json=body)
        return self._req("POST", "/posts", json=body)

    def set_caption(self, media_id: int, caption: str) -> None:
        self._req("POST", f"/media/{media_id}", json={"caption": caption})

    def published_posts(self, after: str | None = None) -> list[dict]:
        posts, page = [], 1
        while True:
            params: dict[str, Any] = {"status": "publish", "per_page": 100, "page": page, "_embed": "wp:featuredmedia"}
            if after:
                params["after"] = after
            r = self.s.get(self.base + "/posts", params=params, timeout=60)
            if r.status_code == 400 and page > 1:
                break
            r.raise_for_status()
            batch = r.json()
            posts += batch
            if page >= int(r.headers.get("X-WP-TotalPages", 1)):
                break
            page += 1
        return posts

    def upload(self, path: Path, alt: str = "") -> dict:
        mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        r = self.s.post(
            self.base + "/media",
            headers={"Content-Disposition": f'attachment; filename="{path.name}"', "Content-Type": mime},
            data=path.read_bytes(),
            timeout=120,
        )
        if r.status_code >= 400:
            raise RuntimeError(f"Upload failed {r.status_code}: {r.text[:300]}")
        media = r.json()
        if alt:
            self._req("POST", f"/media/{media['id']}", json={"alt_text": alt})
        return media
