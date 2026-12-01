"""Turn product picks into affiliate links."""
from __future__ import annotations

from urllib.parse import quote, quote_plus, urlencode, urlparse, parse_qsl, urlunparse

from .config import settings
from .models import ProductPick


def _with_query(url: str, **params: str) -> str:
    parts = urlparse(url)
    q = dict(parse_qsl(parts.query))
    q.update(params)
    return urlunparse(parts._replace(query=urlencode(q)))


def amazon(url: str | None = None, *, asin: str = "", query: str = "") -> tuple[str, bool]:
    if asin:
        url = f"https://www.amazon.com/dp/{asin}"
    elif not url:
        url = f"https://www.amazon.com/s?k={quote_plus(query)}"
    if settings.amazon_tag:
        return _with_query(url, tag=settings.amazon_tag), True
    return url, False


def etsy(url: str | None = None, *, query: str = "") -> tuple[str, bool]:
    if not url:
        url = f"https://www.etsy.com/search?q={quote_plus(query)}"
    if settings.rakuten_id and settings.etsy_mid:
        deep = (
            "https://click.linksynergy.com/deeplink?"
            f"id={quote(settings.rakuten_id)}&mid={quote(settings.etsy_mid)}&murl={quote(url, safe='')}"
        )
        return deep, True
    return url, False


def resolve(pick: ProductPick, catalog: dict[str, dict]) -> tuple[str, bool, bool]:
    """Returns (url, is_affiliate, is_specific_listing)."""
    item = catalog.get(pick.catalog_id) if pick.catalog_id else None
    if item:
        store = item.get("store", pick.store)
        if store == "amazon":
            url, aff = amazon(item.get("url"), asin=item.get("asin", ""), query=pick.search_query)
        else:
            url, aff = etsy(item.get("url"), query=pick.search_query)
        return url, aff, bool(item.get("url") or item.get("asin"))
    if pick.store == "amazon":
        url, aff = amazon(query=pick.search_query)
    else:
        url, aff = etsy(query=pick.search_query)
    return url, aff, False
