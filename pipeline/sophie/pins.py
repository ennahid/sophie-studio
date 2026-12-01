"""Pin images (1000x1500) and a Pinterest bulk-upload CSV for published posts.

Pinterest only allows approved schedulers, so this never posts to Pinterest itself. It produces
images (uploaded to WordPress so they have a public URL) and a CSV you upload in Pinterest's
"Create Pin > Bulk create Pins" screen, which schedules them natively.
"""
from __future__ import annotations

import csv
import html
import io
import math
import random
import re
from datetime import date, datetime, timedelta
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from .config import ASSETS, DATA, settings

W, H = 1000, 1500
PALETTE = {
    "cream": (247, 241, 232),
    "terracotta": (181, 84, 60),
    "ink": (38, 33, 30),
    "sage": (122, 140, 112),
    "saffron": (222, 165, 64),
    "teal": (31, 94, 99),
}
CSV_HEADER = ["Title", "Media URL", "Pinterest board", "Thumbnail", "Description", "Link", "Publish date", "Keywords"]


def _font(kind: str, size: int, weight: str = "Bold") -> ImageFont.FreeTypeFont:
    path = ASSETS / "fonts" / ("PlayfairDisplay.ttf" if kind == "serif" else "Inter.ttf")
    f = ImageFont.truetype(str(path), size)
    try:
        f.set_variation_by_name(weight)
    except Exception:
        pass
    return f


def _wrap(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, width: int) -> list[str]:
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = f"{cur} {w}".strip()
        if draw.textlength(trial, font=font) <= width:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def _fit(draw, text, kind, max_w, max_h, start=110, min_size=44, weight="Bold"):
    size = start
    while size >= min_size:
        f = _font(kind, size, weight)
        lines = _wrap(draw, text, f, max_w)
        lh = int(size * 1.15)
        if len(lines) * lh <= max_h and all(draw.textlength(l, font=f) <= max_w for l in lines):
            return f, lines, lh
        size -= 4
    f = _font(kind, min_size, weight)
    return f, _wrap(draw, text, f, max_w), int(min_size * 1.15)


def _text_block(draw, lines, font, lh, cx, top, fill):
    for i, line in enumerate(lines):
        tw = draw.textlength(line, font=font)
        draw.text((cx - tw / 2, top + i * lh), line, font=font, fill=fill)


def _cover(img: Image.Image, w: int, h: int) -> Image.Image:
    return ImageOps.fit(img.convert("RGB"), (w, h), Image.LANCZOS, centering=(0.5, 0.45))


def _pattern(seed: int) -> Image.Image:
    """Zellige-inspired eight-point star tiling, drawn from scratch (no third-party art)."""
    rnd = random.Random(seed)
    bg, fg, accent = rnd.choice([
        ("cream", "terracotta", "teal"), ("teal", "cream", "saffron"), ("terracotta", "cream", "saffron"), ("cream", "sage", "terracotta"),
    ])
    img = Image.new("RGB", (W, H), PALETTE[bg])
    d = ImageDraw.Draw(img)
    step = 125
    for gy in range(-1, H // step + 2):
        for gx in range(-1, W // step + 2):
            cx, cy = gx * step + (step // 2 if gy % 2 else 0), gy * step
            r1, r2 = step * 0.42, step * 0.24
            pts = []
            for k in range(16):
                ang = math.pi / 8 * k
                r = r1 if k % 2 == 0 else r2
                pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
            d.polygon(pts, outline=PALETTE[fg], width=3)
            d.ellipse([cx - 6, cy - 6, cx + 6, cy + 6], fill=PALETTE[accent])
    return img


def _footer(draw, color):
    f = _font("sans", 30, "SemiBold")
    label = settings.domain.upper()
    tw = draw.textlength(label, font=f)
    draw.text(((W - tw) / 2, H - 90), label, font=f, fill=color)


def template_split(photo, text, seed):
    img = Image.new("RGB", (W, H), PALETTE["cream"])
    img.paste(_cover(photo, W, 930), (0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 930, W, 942], fill=PALETTE["terracotta"])
    f, lines, lh = _fit(d, text, "serif", W - 140, 400, start=96)
    top = 942 + (480 - len(lines) * lh) / 2
    _text_block(d, lines, f, lh, W / 2, top, PALETTE["ink"])
    _footer(d, PALETTE["terracotta"])
    return img


def template_overlay(photo, text, seed):
    img = _cover(photo, W, H)
    grad = Image.new("L", (1, H))
    for y in range(H):
        grad.putpixel((0, y), int(max(0, (y - H * 0.35) / (H * 0.65)) * 215))
    shade = Image.new("RGB", (W, H), (20, 16, 14))
    img = Image.composite(shade, img, grad.resize((W, H)))
    d = ImageDraw.Draw(img)
    f, lines, lh = _fit(d, text, "serif", W - 140, 520, start=108)
    top = H - 140 - len(lines) * lh
    _text_block(d, lines, f, lh, W / 2, top, (255, 255, 255))
    _footer(d, PALETTE["saffron"])
    return img


def template_band(photo, text, seed):
    img = _cover(photo, W, H).filter(ImageFilter.GaussianBlur(0.5))
    d = ImageDraw.Draw(img)
    f, lines, lh = _fit(d, text, "serif", W - 220, 520, start=92)
    bh = len(lines) * lh + 120
    top = (H - bh) / 2
    d.rectangle([60, top, W - 60, top + bh], fill=PALETTE["cream"])
    d.rectangle([80, top + 20, W - 80, top + bh - 20], outline=PALETTE["terracotta"], width=3)
    _text_block(d, lines, f, lh, W / 2, top + 60, PALETTE["ink"])
    _footer(d, (255, 255, 255))
    return img


def template_pattern(_photo, text, seed):
    img = _pattern(seed)
    d = ImageDraw.Draw(img)
    f, lines, lh = _fit(d, text, "serif", W - 260, 700, start=104)
    bh = len(lines) * lh + 160
    top = (H - bh) / 2
    d.rounded_rectangle([90, top, W - 90, top + bh], radius=28, fill=PALETTE["cream"], outline=PALETTE["ink"], width=4)
    _text_block(d, lines, f, lh, W / 2, top + 80, PALETTE["ink"])
    d.rounded_rectangle([W / 2 - 230, H - 112, W / 2 + 230, H - 32], radius=35, fill=PALETTE["cream"])
    _footer(d, PALETTE["terracotta"])
    return img


PHOTO_TEMPLATES = [template_split, template_overlay, template_band]


def make_pin(text: str, photo: Image.Image | None, index: int, seed: int) -> Image.Image:
    if photo is None:
        return template_pattern(None, text, seed + index)
    # Every 4th pin is a pattern pin even when a photo exists, for variety
    if index % 4 == 3:
        return template_pattern(None, text, seed + index)
    return PHOTO_TEMPLATES[index % len(PHOTO_TEMPLATES)](photo, text, seed)


def load_photos(post: dict, topic_id: str | None) -> list[Image.Image]:
    photos: list[Image.Image] = []
    for key in filter(None, [topic_id, post.get("slug")]):
        folder = DATA / "photos" / key
        if folder.is_dir():
            for p in sorted(folder.iterdir()):
                if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
                    photos.append(Image.open(p))
    media = (post.get("_embedded") or {}).get("wp:featuredmedia") or []
    if media and media[0].get("source_url"):
        try:
            r = requests.get(media[0]["source_url"], timeout=60)
            r.raise_for_status()
            photos.insert(0, Image.open(io.BytesIO(r.content)))
        except Exception as e:  # noqa: BLE001
            print(f"    could not fetch featured image: {e}")
    return photos


def schedule_slots(state: dict, count: int, per_day: int, start: date) -> list[str]:
    """Spread pins: at most `per_day` per day across all posts, one post's pins on different days."""
    per = state.setdefault("pins", {}).setdefault("per_day", {})
    hours = [9, 12, 15, 18, 20, 11, 14, 17, 19, 21]
    out, day = [], start
    while len(out) < count:
        key = day.isoformat()
        used = per.get(key, 0)
        if used < per_day:
            out.append(datetime(day.year, day.month, day.day, hours[used % len(hours)]).isoformat())
            per[key] = used + 1
            day += timedelta(days=3)  # same post's next pin a few days later
        else:
            day += timedelta(days=1)
    return out


def csv_rows_path() -> Path:
    p = DATA / "pins" / f"pinterest-bulk-{date.today().isoformat()}.csv"
    p.parent.mkdir(parents=True, exist_ok=True)
    if not p.exists():
        with p.open("w", newline="") as fh:
            csv.writer(fh).writerow(CSV_HEADER)
    return p


def strip_html(s: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", s or "")).strip()
