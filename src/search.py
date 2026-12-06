"""Web search utilities and source formatting."""

import logging
import re
from typing import Any
from ddgs import DDGS

from src.config import MAX_SEARCH_RESULTS

LOG = logging.getLogger(__name__)

_STOP_WORDS = {
    "nasıl", "nedir", "neler", "neden", "hangi", "için", "ile", "ve",
    "yılında", "hakkında", "üzerine", "olan", "gibi", "dair", "how",
    "what", "why", "the", "and", "for", "of", "in", "on", "to",
}


def _simplify_query(topic: str) -> str:
    words = [
        w for w in re.split(r"\s+", topic.strip())
        if w and w.casefold() not in _STOP_WORDS
    ]
    return " ".join(words[:6]) if words else topic


def search_web(topic: str, max_results: int = MAX_SEARCH_RESULTS) -> list[dict[str, Any]]:
    """Search the web using DDGS with backend and simplified-query fallbacks."""
    queries = [topic]
    short_query = _simplify_query(topic)
    if short_query and short_query != topic:
        queries.append(short_query)

    backends = ("auto", "duckduckgo", "bing", "brave")

    for q in queries:
        for backend in backends:
            try:
                results = DDGS(timeout=10).text(
                    q, max_results=max_results, backend=backend
                )
                items = list(results) if results else []
                if items:
                    return items
            except Exception as exc:
                LOG.debug("Search failed (query=%r, backend=%s): %s", q, backend, exc)

    LOG.warning("Web search failed for topic %r: No results found across backends.", topic)
    return []


def format_sources(results: list[dict[str, Any]], max_body_chars: int = 1500) -> str:
    """Format search results as numbered evidence blocks for LLM prompts."""
    if not results:
        return "No sources found."

    lines = []
    for idx, item in enumerate(results, start=1):
        title = item.get("title", "Untitled")
        body = (item.get("body") or "")[:max_body_chars]
        href = item.get("href", "")
        lines.append(f"[{idx}] {title}: {body} ({href})")
    return "\n".join(lines)


def format_references(results: list[dict[str, Any]], numbered: bool = True) -> str:
    """Format search results as a Markdown reference list."""
    lines = []
    for idx, item in enumerate(results, start=1):
        title = item.get("title", "Untitled")
        href = item.get("href", "")
        if numbered:
            lines.append(f"- [{idx}] {title} ({href})")
        else:
            lines.append(f"- {title} ({href})")
    return "\n".join(lines)