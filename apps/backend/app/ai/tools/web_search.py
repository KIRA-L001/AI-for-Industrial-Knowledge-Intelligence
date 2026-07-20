"""Live web search tool for KIRA.

Used ONLY when the planner detects a "latest / today / current / news / new
regulation / vendor documentation / industry update / standards / external
reference" intent (see `app.ai.planner`). It scrapes the DuckDuckGo HTML
results page (no API key required) and returns a clean, citation-friendly text
block. Fails gracefully (empty, ok=False) when offline so the rest of the
pipeline is unaffected.

Swap `_duckduckgo` for a keyed provider (Bing/Serper/Tavily) by editing one
function — the tool contract stays the same.
"""

from __future__ import annotations

import html
import logging
import re
import time
from dataclasses import dataclass

from app.core.config import get_settings

logger = logging.getLogger("kira.websearch")


@dataclass
class WebResult:
    title: str
    url: str
    snippet: str


_DDG_URL = "https://html.duckduckgo.com/html/"


def _parse_ddg(html_text: str, limit: int) -> list[WebResult]:
    """Extract result cards from DuckDuckGo's HTML response."""
    results: list[WebResult] = []
    # Each result is wrapped in a block with class "result__a" (title/link) and
    # "result__snippet" (text). We pair them by order.
    titles = re.findall(r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', html_text, re.S)
    snippets = re.findall(r'class="result__snippet"[^>]*>(.*?)</a>', html_text, re.S)
    for i, (href, title) in enumerate(titles[:limit]):
        snippet = snippets[i] if i < len(snippets) else ""
        results.append(WebResult(
            title=_clean(title),
            url=html.unescape(href),
            snippet=_clean(snippet),
        ))
    return results


def _clean(text: str) -> str:
    text = re.sub(r"<[^>]+>", "", text)
    return html.unescape(text).strip()


async def search_web(query: str, *, limit: int = 5, timeout: float = 10.0) -> list[WebResult]:
    """Run a live web search and return cleaned results.

    Returns an empty list on any failure (offline, blocked, parse error).
    """
    settings = get_settings()
    limit = min(limit, settings.web_search_max_results)
    try:
        import httpx

        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            resp = await client.post(
                _DDG_URL,
                data={"q": query, "kl": "us-en"},
                headers={"User-Agent": "Mozilla/5.0 (compatible; KIRA/1.0)"},
            )
            resp.raise_for_status()
            results = _parse_ddg(resp.text, limit)
            logger.info("WEBSEARCH query=%r hits=%d", query, len(results))
            return results
    except Exception as exc:  # noqa: BLE001 - never break the chat on web failure
        logger.warning("WEBSEARCH failed for %r: %s", query, exc)
        return []
