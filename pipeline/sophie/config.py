from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(os.environ.get("SOPHIE_ROOT", Path(__file__).resolve().parent.parent))
CONTENT = Path(os.environ.get("SOPHIE_CONTENT", ROOT / "content"))
DATA = Path(os.environ.get("SOPHIE_DATA", ROOT / "data"))
ASSETS = Path(os.environ.get("SOPHIE_ASSETS", Path(__file__).resolve().parent.parent / "assets"))


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


@dataclass
class Settings:
    site_name: str = field(default_factory=lambda: _env("SITE_NAME", "Sophie Studio"))
    domain: str = field(default_factory=lambda: _env("DOMAIN", "example.com"))
    wp_url: str = field(default_factory=lambda: _env("WP_URL").rstrip("/"))
    wp_user: str = field(default_factory=lambda: _env("WP_PIPELINE_USER", "pipeline"))
    wp_app_password: str = field(default_factory=lambda: _env("WP_PIPELINE_APP_PASSWORD"))
    model: str = field(default_factory=lambda: _env("CLAUDE_MODEL", "claude-sonnet-5-5"))
    effort: str = field(default_factory=lambda: _env("CLAUDE_EFFORT", "high"))
    amazon_tag: str = field(default_factory=lambda: _env("AMAZON_TAG"))
    rakuten_id: str = field(default_factory=lambda: _env("RAKUTEN_ID"))
    etsy_mid: str = field(default_factory=lambda: _env("ETSY_RAKUTEN_MID"))
    default_board: str = field(default_factory=lambda: _env("PINTEREST_DEFAULT_BOARD", "Home Decor Ideas"))
    # true: posts go live straight away. false: they wait in WordPress as Pending Review.
    auto_publish: bool = field(default_factory=lambda: _env("AUTO_PUBLISH", "false").lower() in ("1", "true", "yes", "on"))
    pexels_key: str = field(default_factory=lambda: _env("PEXELS_API_KEY"))

    def require_wp(self) -> None:
        missing = [n for n, v in [("WP_URL", self.wp_url), ("WP_PIPELINE_APP_PASSWORD", self.wp_app_password)] if not v]
        if missing:
            raise SystemExit(f"Missing in .env: {', '.join(missing)} (scripts/wp-init.sh fills these)")

    def require_claude(self) -> None:
        if not (os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")):
            raise SystemExit("Missing ANTHROPIC_API_KEY in .env")


settings = Settings()

# "ideas": one numbered idea per section with its own photo and a few "get the look" links (decor posts).
# "picks": product-card gift guides. A topic's `format:` in calendar.yaml overrides this.
IDEAS_CATEGORIES = {"home-decor", "seasonal-decor", "entertaining"}


def post_format(topic: dict) -> str:
    f = (topic.get("format") or "").strip().lower()
    if f in ("ideas", "picks"):
        return f
    return "ideas" if topic.get("category") in IDEAS_CATEGORIES else "picks"
