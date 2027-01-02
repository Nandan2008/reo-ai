"""Real facts and photos for pages about a well-known subject, from Wikipedia.

Only the subject's name is sent (e.g. "Enzo Ferrari", "Ferrari 250 GTO"), never anything about the user. Personal
pages never come here. Wikipedia asks automated clients to name a contact page, so Reo names its own project page.
"""

from __future__ import annotations

import asyncio
import logging
import re
from typing import Any
from urllib.parse import quote

log = logging.getLogger(__name__)

USER_AGENT = "Reo/0.8 (https://github.com/Nandan2008/reo-ai)"
_API = "https://en.wikipedia.org/w/api.php"
_SUMMARY = "https://en.wikipedia.org/api/rest_v1/page/summary/"


def _sized(thumb: str, original_width: int, width: int) -> str:
    """A thumbnail address at `width` pixels, for an original wider than that."""
    return re.sub(r"/\d+px-", f"/{width}px-", thumb, count=1)


async def _get(client: Any, url: str, **params: Any) -> dict[str, Any]:
    try:
        r = await client.get(url, params=params or None)
        if r.status_code != 200:
            return {}
        data = r.json()
        return data if isinstance(data, dict) else {}
    except Exception as exc:  # noqa: BLE001 - offline or slow: the page is made without it
        log.debug("wikipedia request failed: %s", exc)
        return {}


async def lookup(client: Any, name: str, hint: str = "") -> dict[str, str]:
    """{"title", "extract", "image", "url"} for the article that best matches `name`; {} when there is none."""
    name = " ".join(str(name or "").split())[:120]
    if len(name) < 2:
        return {}
    data = await _get(client, _SUMMARY + quote(name.replace(" ", "_"), safe=""))
    if data.get("type") != "standard":
        found = await _get(client, _API, action="query", list="search", srsearch=f"{name} {hint}".strip(),
                           format="json", srlimit=1)
        hits = (found.get("query") or {}).get("search") or []
        if not hits:
            return {}
        data = await _get(client, _SUMMARY + quote(str(hits[0]["title"]).replace(" ", "_"), safe=""))
        if data.get("type") != "standard":
            return {}
    thumb = (data.get("thumbnail") or {}).get("source", "")
    original = data.get("originalimage") or {}
    width = int(original.get("width") or 0)
    if width and width <= 1280 and original.get("source"):
        image = str(original["source"])  # small already: a thumbnail at full size is refused
    else:
        image = _sized(thumb, width, 1280) if thumb else ""
    return {"title": str(data.get("title", "")), "extract": str(data.get("extract", ""))[:1500],
            "image": image,
            "url": str(((data.get("content_urls") or {}).get("desktop") or {}).get("page", ""))}


def _client() -> Any:
    import httpx

    return httpx.AsyncClient(headers={"User-Agent": USER_AGENT}, timeout=8.0, follow_redirects=True)


async def subject_facts(subject: str) -> dict[str, str]:
    """What Wikipedia says about the page's subject, to ground the brain's words. "text" is the whole article, used
    to check the dates and numbers the brain writes."""
    async with _client() as client:
        found = await lookup(client, subject)
        if found.get("title"):
            data = await _get(client, _API, action="query", prop="extracts", explaintext=1, redirects=1,
                              titles=found["title"], format="json", formatversion=2)
            pages = (data.get("query") or {}).get("pages") or [{}]
            found["text"] = str(pages[0].get("extract", ""))[:60000]
        return found


async def about_items(names: list[str], hint: str = "") -> list[dict[str, str]]:
    """A real photo and Wikipedia's first sentence for each named thing ({} where none was found), fetched together.
    A search result is only used when its title shares a word with the name, so a vague name gets nothing wrong."""
    async with _client() as client:
        found = await asyncio.gather(*(lookup(client, n, hint) for n in names))
    out: list[dict[str, str]] = []
    for name, f in zip(names, found):
        words = {w for w in re.findall(r"[a-z0-9]{3,}", name.lower())}
        title = set(re.findall(r"[a-z0-9]{3,}", f.get("title", "").lower()))
        if not f or (words and not words & title):
            out.append({})
            continue
        first = re.split(r"(?<=[.!?])\s+(?=[A-Z])", f.get("extract", "").strip())[0][:220]
        out.append({"image": f.get("image", ""), "text": first})
    return out


async def photos_for_items(names: list[str], hint: str = "") -> list[str]:
    """A real photo for each named thing ("" where none was found)."""
    return [f.get("image", "") for f in await about_items(names, hint)]
