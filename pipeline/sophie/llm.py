"""Thin wrapper around the Claude API: one structured-output call per pipeline step."""
from __future__ import annotations

import csv
import sys
from datetime import datetime, timezone
from typing import TypeVar

import anthropic
from pydantic import BaseModel

from .config import DATA, settings

T = TypeVar("T", bound=BaseModel)

_client: anthropic.Anthropic | None = None


def client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        settings.require_claude()
        _client = anthropic.Anthropic(max_retries=4, timeout=900)
    return _client


def generate(system: str, prompt: str, output: type[T], *, effort: str | None = None) -> T:
    """Ask Claude for an object of type `output`. Streams so long articles don't hit HTTP timeouts.

    Server-side fallbacks are on: if the main model declines a request, the API retries it on a
    fallback model inside the same call instead of failing the run.
    """
    with client().beta.messages.stream(
        model=settings.model,
        max_tokens=64000,
        system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": prompt}],
        output_format=output,
        output_config={"effort": effort or settings.effort},
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
    ) as stream:
        message = stream.get_final_message()

    if message.stop_reason == "refusal":
        details = getattr(message, "stop_details", None)
        raise RuntimeError(f"Claude declined this request ({getattr(details, 'category', None)}): {getattr(details, 'explanation', '')}")
    if message.stop_reason == "max_tokens":
        raise RuntimeError("Claude ran out of output tokens; shorten the brief or split the article.")
    parsed = getattr(message, "parsed_output", None)
    if parsed is None:
        raise RuntimeError("Claude returned no structured output.")
    u = message.usage
    print(f"    [claude] {message.model} in={u.input_tokens} out={u.output_tokens} cache_read={u.cache_read_input_tokens or 0}", file=sys.stderr)
    _log_usage(message.model, output.__name__, u)
    return parsed


def _log_usage(model: str, step: str, u) -> None:
    """Append token counts to data/usage.csv so the real cost per post can be checked later (`sophie cost`)."""
    path = DATA / "usage.csv"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        new = not path.exists()
        with path.open("a", newline="") as fh:
            w = csv.writer(fh)
            if new:
                w.writerow(["time", "model", "step", "input", "output", "cache_read", "cache_write"])
            w.writerow([datetime.now(timezone.utc).isoformat(timespec="seconds"), model, step, u.input_tokens,
                        u.output_tokens, u.cache_read_input_tokens or 0, u.cache_creation_input_tokens or 0])
    except OSError as e:
        print(f"    could not write usage log: {e}", file=sys.stderr)
