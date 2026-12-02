"""Files the pipeline reads (calendar, catalog, voice) and writes (drafts, state)."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from .config import CONTENT, DATA
from .models import Draft


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def load_calendar() -> list[dict[str, Any]]:
    data = yaml.safe_load((CONTENT / "calendar.yaml").read_text()) or {}
    topics = data.get("topics") or []
    seen: set[str] = set()
    for t in topics:
        if t["id"] in seen:
            raise SystemExit(f"calendar.yaml: duplicate id {t['id']}")
        seen.add(t["id"])
        t.setdefault("status", "queued")
        if t.get("publish_by") is not None:
            t["publish_by"] = str(t["publish_by"])
    return topics


def topic(topic_id: str) -> dict[str, Any]:
    for t in load_calendar():
        if t["id"] == topic_id:
            return t
    raise SystemExit(f"No topic with id '{topic_id}' in content/calendar.yaml")


def load_catalog() -> list[dict[str, Any]]:
    path = CONTENT / "products.yaml"
    if not path.exists():
        return []
    return (yaml.safe_load(path.read_text()) or {}).get("products") or []


def voice() -> str:
    return (CONTENT / "voice.md").read_text()


# ---- state ---------------------------------------------------------------

def _state_path() -> Path:
    return DATA / "state.json"


def load_state() -> dict[str, Any]:
    p = _state_path()
    if p.exists():
        return json.loads(p.read_text())
    return {"topics": {}, "pins": {"done_post_ids": []}}


def save_state(state: dict[str, Any]) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    tmp = _state_path().with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2, sort_keys=True))
    tmp.replace(_state_path())


def mark(topic_id: str, **fields: Any) -> None:
    state = load_state()
    state["topics"].setdefault(topic_id, {}).update(fields)
    save_state(state)


def next_topics(n: int) -> list[dict[str, Any]]:
    state = load_state()["topics"]
    out = []
    for t in load_calendar():
        if t["status"] != "queued":
            continue
        if state.get(t["id"], {}).get("drafted_at"):
            continue
        out.append(t)
        if len(out) >= n:
            break
    return out


# ---- drafts --------------------------------------------------------------

def draft_path(topic_id: str) -> Path:
    return DATA / "drafts" / f"{topic_id}.json"


def save_draft(d: Draft) -> Path:
    p = draft_path(d.topic_id)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(d.model_dump_json(indent=2))
    return p


def load_draft(topic_id: str) -> Draft:
    p = draft_path(topic_id)
    if not p.exists():
        raise SystemExit(f"No draft for '{topic_id}'. Run: sophie draft {topic_id}")
    raw = json.loads(p.read_text())
    # Drafts written before the hands-off update lack these fields
    art = raw.get("article", {})
    art.setdefault("top_picks_md", "")
    art.setdefault("editors_take_md", "")
    art.setdefault("photo_queries", [])
    art.setdefault("comparison", [])
    art.setdefault("image_prompts", [])
    for sec in art.get("sections", []):
        sec.setdefault("photo_query", "")
        sec.setdefault("image_prompt", "")
        for pick in sec.get("products", []):
            pick.setdefault("skip_if", "")
            pick.setdefault("photo_query", "")
            pick["store"] = "amazon"  # the site is Amazon-only since the ads-first switch
    return Draft.model_validate(raw)
