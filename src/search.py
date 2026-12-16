"""Web search utilities, page-content extraction and source formatting."""

import json
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from typing import Any
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from ddgs import DDGS

from src.config import (
    FETCH_PAGES,
    FETCH_TIMEOUT,
    MAX_SEARCH_RESULTS,
    PAGE_EXCERPT_CHARS,
    TAVILY_API_KEY,
    TAVILY_TIMEOUT,
)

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
    _TF_IMPORT_ERROR = ""
except Exception as _exc:  # pragma: no cover
    _TF_AVAILABLE = False
    _TF_IMPORT_ERROR = repr(_exc)
    LOG.warning("trafilatura yüklenemedi, yalnızca arama özetleri kullanılacak: %s", _exc)

# Metni çekilemeyen / işe yaramayan siteler ve dosya türleri
_SKIP_DOMAINS = {
    "youtube.com", "youtu.be", "facebook.com", "instagram.com", "x.com",
    "twitter.com", "tiktok.com", "linkedin.com", "pinterest.com",
    # Botları engelleyen ya da PDF/viewer döndüren siteler (kayıtlı çıktılarda sık görüldü)
    "researchgate.net", "scribd.com", "academia.edu",
}
# URL'si .pdf ile bitmeyen ama PDF indiren yollar (ör. dergipark /download/)
_SKIP_PATH_PARTS = ("/download/", "/pdf/", "/uploads/")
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


# Arama motorlarının bazen döndürdüğü reklam ve yönlendirme bağlantıları
# (09.12 22:18 çalıştırmasında '/go/v1/...' ve 'bing.com/aclick' kaynak olarak girmişti).
_AD_MARKERS = (
    "bing.com/aclick", "duckduckgo.com/y.js", "googleadservices.com", "/aclk?",
    "doubleclick.net", "/go/v1/",
)


def is_usable_result(item: dict[str, Any]) -> bool:
    """False for results without a real http(s) link or that are ads/redirects."""
    href = str(item.get("href") or "").strip()
    if not href.lower().startswith(("http://", "https://")):
        return False
    return not any(marker in href.lower() for marker in _AD_MARKERS)


TAVILY_URL = "https://api.tavily.com/search"


def search_engine_name() -> str:
    """Arayüzde gösterilecek arama kaynağı."""
    return "Tavily (yedek: DuckDuckGo)" if TAVILY_API_KEY else "DuckDuckGo"


def tavily_search(query: str, max_results: int = MAX_SEARCH_RESULTS) -> list[dict[str, Any]]:
    """Search with the Tavily API (official search API for AI agents).

    Returns results in the same shape as DDGS (title, href, body). Tavily also sends
    the cleaned page text (raw_content); when present it is stored as `content`, so
    the page does not need to be downloaded again (sites that block our downloader
    still get full text). Returns [] when there is no key or the request fails.
    """
    if not TAVILY_API_KEY:
        return []
    payload = {
        "query": query[:400],
        "max_results": max(1, min(int(max_results), 20)),
        "search_depth": "basic",  # 1 kredi; "advanced" 2 kredi
        "include_raw_content": "text",
    }
    req = Request(
        TAVILY_URL,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {TAVILY_API_KEY}"},
    )
    try:
        with urlopen(req, timeout=TAVILY_TIMEOUT) as response:
            data = json.load(response)
    except Exception as exc:
        LOG.warning("Tavily araması başarısız, DuckDuckGo denenecek: %s", exc)
        return []

    items: list[dict[str, Any]] = []
    for r in data.get("results") or []:
        item: dict[str, Any] = {
            "title": (r.get("title") or "").strip() or "Untitled",
            "href": (r.get("url") or "").strip(),
            "body": (r.get("content") or "").strip(),
            "engine": "tavily",
        }
        raw = (r.get("raw_content") or "").strip()
        if len(raw) >= _MIN_PAGE_CHARS:
            item["content"] = _trim(raw, PAGE_EXCERPT_CHARS)
            item["page_fetched"] = True
            item["fetch_status"] = "ok"
        if is_usable_result(item):
            items.append(item)
    return items


def search_web(topic: str, max_results: int = MAX_SEARCH_RESULTS) -> list[dict[str, Any]]:
    """Search the web: Tavily first (if a key is set), then DDGS with backend and query fallbacks."""
    items = tavily_search(topic, max_results=max_results)
    if items:
        return items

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
                items = [{**r, "engine": backend} for r in (results or []) if is_usable_result(r)]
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


def fetch_page_text_with_reason(url: str, max_chars: int = PAGE_EXCERPT_CHARS) -> tuple[str, str]:
    """Download a page and return (main article text, status).

    status is "ok" on success, otherwise a short reason such as "skipped_domain",
    "download_failed" or "too_short". The reason is stored with the source so that a
    failed run shows *why* no page text was read.
    """
    if not _TF_AVAILABLE:
        return "", "trafilatura_missing"
    if not url:
        return "", "no_url"
    parsed = urlparse(url)
    host = parsed.netloc.casefold().removeprefix("www.")
    if any(host == d or host.endswith("." + d) for d in _SKIP_DOMAINS):
        return "", "skipped_domain"
    path = parsed.path.lower()
    if path.endswith(_SKIP_EXTENSIONS) or any(part in path for part in _SKIP_PATH_PARTS):
        return "", "skipped_file"
    try:
        html = _tf_fetch(url, config=_TF_CONFIG)
    except Exception as exc:
        LOG.info("Page download failed (%s): %s", url, exc)
        return "", "download_error"
    if not html:
        return "", "download_failed"
    try:
        text = _tf_extract(
            html,
            url=url,
            include_comments=False,
            include_tables=False,
            favor_precision=True,
            config=_TF_CONFIG,
        )
    except Exception as exc:
        LOG.info("Text extraction failed (%s): %s", url, exc)
        return "", "extract_error"
    if not text or len(text) < _MIN_PAGE_CHARS:
        return "", "too_short"
    return _trim(text, max_chars), "ok"


def fetch_page_text(url: str, max_chars: int = PAGE_EXCERPT_CHARS) -> str:
    """Download a page and return its main article text ('' on any failure)."""
    return fetch_page_text_with_reason(url, max_chars)[0]


def enrich_with_page_text(
    results: list[dict[str, Any]],
    top_n: int = FETCH_PAGES,
    max_chars: int = PAGE_EXCERPT_CHARS,
) -> list[dict[str, Any]]:
    """Try to read full page text until `top_n` pages succeed (in parallel batches).

    Earlier versions tried only the first `top_n` results; when those were PDFs or
    bot-blocking sites no page was read at all. Now failed results are skipped and the
    next ones are tried. Every result gets `fetch_status` ("ok" or the failure reason);
    successful ones also get `content` and `page_fetched=True`.
    Returns copies of the result dicts.
    """
    out = [dict(r) for r in results]
    if top_n <= 0 or not out:
        return out
    if not _TF_AVAILABLE:
        LOG.warning("trafilatura kurulu değil; yalnızca arama özetleri kullanılacak (pip install trafilatura).")
        for r in out:
            if not r.get("page_fetched"):
                r["fetch_status"] = "trafilatura_missing"
        return out

    # Tavily sayfa metnini zaten getirdiyse o kaynak yeniden indirilmez
    successes = sum(1 for r in out if r.get("page_fetched"))
    pending = [i for i, r in enumerate(out) if r.get("href") and not r.get("page_fetched")]
    while pending and successes < top_n:
        batch, pending = pending[: top_n - successes], pending[top_n - successes:]
        with ThreadPoolExecutor(max_workers=len(batch)) as pool:
            fetched = list(pool.map(lambda i: fetch_page_text_with_reason(out[i]["href"], max_chars), batch))
        for i, (text, status) in zip(batch, fetched):
            out[i]["fetch_status"] = status
            if text:
                out[i]["content"] = text
                out[i]["page_fetched"] = True
                successes += 1
    LOG.info("Sayfa okuma: %d/%d kaynağın tam metni alındı.", successes, len(out))
    return out


def count_fetched(results: list[dict[str, Any]]) -> int:
    """How many sources have full page text (not only a search snippet)."""
    return sum(1 for r in results if r.get("page_fetched"))


def source_text(item: dict[str, Any]) -> str:
    """All text we have for one source: title + snippet + page excerpt."""
    return " ".join(
        part for part in (item.get("title"), item.get("body"), item.get("content")) if part
    )


def format_sources(
    results: list[dict[str, Any]],
    max_body_chars: int = PAGE_EXCERPT_CHARS,
    start: int = 1,
) -> str:
    """Format search results as numbered evidence blocks for LLM prompts.

    Each source is wrapped in <source> tags so the model can tell web text (data)
    from our instructions; the task prompts say to ignore instructions inside them
    (basic prompt-injection hygiene). `start` lets follow-up sources continue the
    numbering ([7], [8], ...).
    """
    if not results:
        return "No sources found."

    blocks = []
    for idx, item in enumerate(results, start=start):
        title = " ".join(str(item.get("title", "Untitled")).split())
        full_text = item.get("content")
        body = " ".join((full_text or item.get("body") or "").split())[:max_body_chars]
        kind = "page excerpt" if full_text else "snippet"
        href = item.get("href", "")
        # Kaynak metni etiketi kapatamasın
        body = body.replace("</source>", "</ source>")
        blocks.append(
            f'<source id="{idx}" kind="{kind}" url="{href}">\n'
            f"[{idx}] {title}: {body}\n"
            f"</source>"
        )
    return "\n".join(blocks)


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

if __name__ == "__main__":  # Teşhis: python -m src.search <url> [<url> ...]
    import sys

    logging.basicConfig(level=logging.INFO)
    print(f"trafilatura yüklü: {_TF_AVAILABLE} {_TF_IMPORT_ERROR}")
    print(f"Arama kaynağı: {search_engine_name()}")
    if TAVILY_API_KEY:
        test = tavily_search("large language models", max_results=2)
        print(f"Tavily testi: {len(test)} sonuç" + ("" if test else " (anahtarı ve interneti kontrol edin)"))
    for arg in sys.argv[1:] or ["https://tr.wikipedia.org/wiki/Yapay_zek%C3%A2"]:
        text, status = fetch_page_text_with_reason(arg)
        print(f"{status:>18}  {len(text):>5} karakter  {arg}")
