"""Web search utilities, page-content extraction and source formatting."""

import logging
import re
from concurrent.futures import ThreadPoolExecutor
from typing import Any
from urllib.parse import urlparse

from ddgs import DDGS

from src.config import FETCH_PAGES, FETCH_TIMEOUT, MAX_SEARCH_RESULTS, PAGE_EXCERPT_CHARS

LOG = logging.getLogger(__name__)

try:  # trafilatura yoksa uygulama yine çalışır, sadece arama özetlerini kullanır
    from trafilatura import extract as _tf_extract
    from trafilatura import fetch_url as _tf_fetch
    from trafilatura.settings import use_config

    _TF_CONFIG = use_config()
    _TF_CONFIG.set("DEFAULT", "DOWNLOAD_TIMEOUT", str(FETCH_TIMEOUT))
    # Streamlit scripti ana thread'de çalıştırmaz; sinyal tabanlı timeout orada hata verir.
    _TF_CONFIG.set("DEFAULT", "EXTRACTION_TIMEOUT", "0")
    _TF_AVAILABLE = True
except Exception:  # pragma: no cover
    _TF_AVAILABLE = False

# Metni çekilemeyen / işe yaramayan siteler ve dosya türleri
_SKIP_DOMAINS = {
    "youtube.com", "youtu.be", "facebook.com", "instagram.com", "x.com",
    "twitter.com", "tiktok.com", "linkedin.com", "pinterest.com",
}
_SKIP_EXTENSIONS = (".pdf", ".doc", ".docx", ".ppt", ".pptx", ".xls", ".xlsx", ".zip")
_MIN_PAGE_CHARS = 200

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


def _trim(text: str, limit: int) -> str:
    """Trim to `limit` chars, preferring a sentence/paragraph boundary."""
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(text) <= limit:
        return text
    cut = text[:limit]
    boundary = max(cut.rfind(". "), cut.rfind("\n"))
    if boundary > limit * 0.6:
        cut = cut[: boundary + 1]
    return cut.strip() + " …"


def fetch_page_text(url: str, max_chars: int = PAGE_EXCERPT_CHARS) -> str:
    """Download a page and return its main article text ('' on any failure)."""
    if not _TF_AVAILABLE or not url:
        return ""
    host = urlparse(url).netloc.casefold().removeprefix("www.")
    if any(host == d or host.endswith("." + d) for d in _SKIP_DOMAINS):
        return ""
    if url.lower().split("?")[0].endswith(_SKIP_EXTENSIONS):
        return ""
    try:
        html = _tf_fetch(url, config=_TF_CONFIG)
        if not html:
            return ""
        text = _tf_extract(
            html,
            url=url,
            include_comments=False,
            include_tables=False,
            favor_precision=True,
            config=_TF_CONFIG,
        )
    except Exception as exc:
        LOG.debug("Page fetch failed (%s): %s", url, exc)
        return ""
    if not text or len(text) < _MIN_PAGE_CHARS:
        return ""
    return _trim(text, max_chars)


def enrich_with_page_text(
    results: list[dict[str, Any]],
    top_n: int = FETCH_PAGES,
    max_chars: int = PAGE_EXCERPT_CHARS,
) -> list[dict[str, Any]]:
    """Fetch full page text for the first `top_n` results (in parallel).

    Returns copies of the result dicts. Successful fetches get `content` and
    `page_fetched=True`; failures keep only the original search snippet.
    """
    out = [dict(r) for r in results]
    if top_n <= 0 or not out:
        return out
    if not _TF_AVAILABLE:
        LOG.warning("trafilatura kurulu değil; yalnızca arama özetleri kullanılacak (pip install trafilatura).")
        return out

    targets = [i for i, r in enumerate(out) if r.get("href")][:top_n]
    if not targets:
        return out
    with ThreadPoolExecutor(max_workers=len(targets)) as pool:
        texts = list(pool.map(lambda i: fetch_page_text(out[i]["href"], max_chars), targets))
    for i, text in zip(targets, texts):
        if text:
            out[i]["content"] = text
            out[i]["page_fetched"] = True
    return out


def format_sources(results: list[dict[str, Any]], max_body_chars: int = PAGE_EXCERPT_CHARS) -> str:
    """Format search results as numbered evidence blocks for LLM prompts."""
    if not results:
        return "No sources found."

    lines = []
    for idx, item in enumerate(results, start=1):
        title = item.get("title", "Untitled")
        full_text = item.get("content")
        body = " ".join((full_text or item.get("body") or "").split())[:max_body_chars]
        kind = "page excerpt" if full_text else "snippet"
        href = item.get("href", "")
        lines.append(f"[{idx}] {title} ({kind}): {body} ({href})")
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