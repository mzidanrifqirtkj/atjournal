"""Search Garuda (Garba Rujukan Digital), the Indonesian national article index.

Garuda has no API, so its search page is parsed. Many SINTA 4-6 journals are in
Garuda but not in OpenAlex or Crossref search results.
"""

from __future__ import annotations

import re

import httpx
from selectolax.lexbor import LexborHTMLParser

from .metadata import LookupFailed, normalize_doi

BASE = "https://garuda.kemdiktisaintek.go.id"
SEARCH_URL = f"{BASE}/documents"
# Garuda has no polite pool, so the contact email in the shared client's
# User-Agent is not sent there.
HEADERS = {"User-Agent": "atjournal/0.1"}
ABSTRACT_CHARS = 400


def _text(node) -> str:
    return re.sub(r"\s+", " ", node.text() if node else "").strip()


def _dedupe_title(title: str) -> str:
    """Garuda often shows "Title: Title" (title repeated as subtitle)."""
    head, sep, tail = title.partition(":")
    if sep and head.strip().lower() == tail.strip().lower():
        return head.strip()
    return title


def parse_results(html: str) -> list[dict]:
    items = []
    for node in LexborHTMLParser(html).css("div.article-item"):
        link = node.css_first("a.title-article")
        subtitles = [_text(n) for n in node.css("xmp.subtitle-article")]
        doi = pdf = source = None
        for a in node.css("a.title-citation"):
            href = a.attributes.get("href") or ""
            label = _text(a).lower()
            if "doi.org/" in href:
                doi = normalize_doi(href)
            elif "download original" in label:
                pdf = href
            elif "original source" in label:
                source = href
        journal = subtitles[0] if subtitles else ""
        year = re.search(r"\((\d{4})\)", journal)
        abstract = _text(node.css_first("xmp.abstract-article"))
        items.append({
            "title": _dedupe_title(_text(link)),
            "authors": [_text(a) for a in node.css("a.author-article")],
            "journal": journal,
            "year": int(year.group(1)) if year else None,
            "publisher": subtitles[1] if len(subtitles) > 1 else None,
            "doi": doi,
            "pdf_url": pdf,
            "source_url": source,
            "url": BASE + link.attributes["href"] if link and link.attributes.get("href") else None,
            "abstract": abstract[:ABSTRACT_CHARS],
        })
    return items


async def search(client: httpx.AsyncClient, query: str, page: int = 1) -> list[dict]:
    try:
        resp = await client.get(SEARCH_URL, params={"select": "title", "q": query, "page": page}, headers=HEADERS)
    except httpx.HTTPError as exc:
        raise LookupFailed(f"Garuda: {exc.__class__.__name__}") from exc
    if resp.status_code != 200:
        raise LookupFailed(f"Garuda: HTTP {resp.status_code}")
    return parse_results(resp.text)
