"""AI images from Kie.ai (https://docs.kie.ai/market/z-image/z-image): one per idea plus the featured image.

Tasks are created together, then polled until done, so a 20-idea post doesn't wait 20 times in a row.
Each image is converted to JPEG, uploaded to WordPress with an "AI-generated image" caption, and its
credits are logged to data/image_usage.csv for `sophie cost`.
"""
from __future__ import annotations

import csv
import io
import json
import re
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from PIL import Image

from .config import DATA, settings

API = "https://api.kie.ai/api/v1/jobs"
CAPTION = "AI-generated image"
# If the model rejects an aspect ratio, the next one is tried.
TALL = ["2:3", "3:4", "1:1"]
WIDE = ["3:2", "4:3", "16:9", "1:1"]
_rejected: set[str] = set()  # aspect ratios the model refused during this run


def _headers() -> dict:
    return {"Authorization": f"Bearer {settings.kie_key}", "Content-Type": "application/json"}


def _prompt(p: str) -> str:
    return f"{p.strip().rstrip('.')}. {settings.image_style}"


def _create(prompt: str, aspects: list[str]) -> str | None:
    last = ""
    for ar in [x for x in aspects if x not in _rejected] or aspects[-1:]:
        r = requests.post(f"{API}/createTask", headers=_headers(), timeout=60, json={
            "model": settings.image_model,
            "input": {"prompt": _prompt(prompt), "aspect_ratio": ar, "nsfw_checker": True},
        })
        body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
        if r.ok and body.get("code") == 200 and (body.get("data") or {}).get("taskId"):
            return body["data"]["taskId"]
        last = f"{r.status_code} {body.get('code')} {body.get('msg') or r.text[:200]}"
        if "aspect" in str(body.get("msg", "")).lower():
            _rejected.add(ar)
        if body.get("code") in (401, 402, 429) or r.status_code in (401, 402, 429):
            break  # bad key, no credits or rate limit: another aspect ratio won't help
    raise RuntimeError(f"Kie.ai createTask failed: {last}")


def _log(model: str, credits: float, step: str) -> None:
    path = DATA / "image_usage.csv"
    try:
        new = not path.exists()
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", newline="") as fh:
            w = csv.writer(fh)
            if new:
                w.writerow(["time", "model", "step", "credits"])
            w.writerow([datetime.now(timezone.utc).isoformat(timespec="seconds"), model, step, credits])
    except OSError as e:
        print(f"    could not write image usage log: {e}", file=sys.stderr)


def generate(jobs: list[tuple[str, str, list[str]]], timeout_s: int = 600) -> dict[str, bytes]:
    """jobs: (key, prompt, aspect ratios). Returns {key: jpeg bytes} for the ones that worked."""
    if not settings.kie_key:
        return {}
    pending: dict[str, str] = {}
    for key, prompt, aspects in jobs:
        try:
            pending[_create(prompt, aspects)] = key
        except (requests.RequestException, RuntimeError, ValueError) as e:
            print(f"    image '{key}' not started: {e}", file=sys.stderr)
            if "401" in str(e) or "402" in str(e):
                break
    out: dict[str, bytes] = {}
    deadline, wait = time.time() + timeout_s, 3.0
    while pending and time.time() < deadline:
        time.sleep(wait)
        wait = min(wait * 1.3, 10)
        for task_id, key in list(pending.items()):
            try:
                r = requests.get(f"{API}/recordInfo", params={"taskId": task_id}, headers=_headers(), timeout=30)
                data = (r.json() or {}).get("data") or {}
            except (requests.RequestException, ValueError):
                continue
            state = data.get("state")
            if state == "fail":
                print(f"    image '{key}' failed: {data.get('failCode')} {data.get('failMsg')}", file=sys.stderr)
                pending.pop(task_id)
            elif state == "success":
                pending.pop(task_id)
                try:
                    url = json.loads(data.get("resultJson") or "{}").get("resultUrls", [None])[0]
                    img = requests.get(url, timeout=120)
                    img.raise_for_status()
                    buf = io.BytesIO()
                    Image.open(io.BytesIO(img.content)).convert("RGB").save(buf, "JPEG", quality=84, optimize=True, progressive=True)
                    out[key] = buf.getvalue()
                    _log(data.get("model") or settings.image_model, float(data.get("creditsConsumed") or 0), key)
                except (requests.RequestException, ValueError, OSError, TypeError) as e:
                    print(f"    image '{key}' download failed: {e}", file=sys.stderr)
    for key in pending.values():
        print(f"    image '{key}' timed out", file=sys.stderr)
    return out


def _upload(wp, data: bytes, name: str, alt: str) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / (re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") + ".jpg")
        path.write_bytes(data)
        up = wp.upload(path, alt=alt[:120])
    wp.set_caption(up["id"], CAPTION)
    return {"id": up["id"], "url": up["source_url"], "alt": alt[:120], "credit": CAPTION, "ai": True}


def for_post(wp, d, fmt: str) -> tuple[list[dict], dict[int, dict]]:
    """Featured (+ inline for gift guides) and, for ideas posts, one tall image per idea."""
    a, slug = d.article, d.article.slug
    jobs: list[tuple[str, str, list[str]]] = []
    article_prompts = [p for p in a.image_prompts if p.strip()][: 1 if fmt == "ideas" else 3]
    for i, p in enumerate(article_prompts):
        jobs.append((f"post-{i}", p, WIDE))
    if fmt == "ideas":
        for i, s in enumerate(a.sections):
            if s.image_prompt.strip():
                jobs.append((f"idea-{i}", s.image_prompt, TALL))
    print(f"    generating {len(jobs)} AI images ({settings.image_model})")
    got = generate(jobs)
    media: list[dict] = []
    section: dict[int, dict] = {}
    for i, p in enumerate(article_prompts):
        if f"post-{i}" in got:
            media.append(_upload(wp, got[f"post-{i}"], f"{slug}-{i + 1}", a.title if i == 0 else p[:120]))
    for i, s in enumerate(a.sections):
        if f"idea-{i}" in got:
            section[i] = _upload(wp, got[f"idea-{i}"], f"{slug}-idea-{i + 1}", re.sub(r"^\d+\.\s*", "", s.heading))
    return media, section
