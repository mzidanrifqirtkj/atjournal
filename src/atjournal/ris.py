"""Build RIS citation files that Mendeley, Zotero and EndNote can import."""

from __future__ import annotations

import html
import re
from pathlib import Path

from .metadata import normalize_doi

CROSSREF_TYPES = {
    "journal-article": "JOUR",
    "proceedings-article": "CPAPER",
    "book-chapter": "CHAP",
    "book": "BOOK",
    "monograph": "BOOK",
    "edited-book": "EDBOOK",
    "dissertation": "THES",
    "report": "RPRT",
    "posted-content": "UNPB",
    "dataset": "DATA",
}
OPENALEX_TYPES = {
    "article": "JOUR",
    "review": "JOUR",
    "book-chapter": "CHAP",
    "book": "BOOK",
    "dissertation": "THES",
    "report": "RPRT",
    "preprint": "UNPB",
    "dataset": "DATA",
}


def _clean(text: str | None) -> str | None:
    if not text:
        return None
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    return text or None


def _pages(page: str | None) -> tuple[str | None, str | None]:
    if not page:
        return None, None
    parts = re.split(r"\s*[-–]\s*", str(page), maxsplit=1)
    start = parts[0] or None
    end = parts[1] if len(parts) > 1 and parts[1] else None
    return start, end


def _empty(doi: str | None) -> dict:
    return {
        "type": "GEN", "title": None, "authors": [], "journal": None, "year": None,
        "volume": None, "issue": None, "start_page": None, "end_page": None,
        "issn": [], "publisher": None, "doi": doi, "abstract": None,
    }


def from_crossref(msg: dict) -> dict:
    rec = _empty(normalize_doi(msg.get("DOI") or ""))
    rec["type"] = CROSSREF_TYPES.get(msg.get("type", ""), "GEN")
    rec["title"] = _clean((msg.get("title") or [None])[0])
    for a in msg.get("author") or []:
        if a.get("family"):
            rec["authors"].append(f"{a['family']}, {a['given']}" if a.get("given") else a["family"])
        elif a.get("name"):
            rec["authors"].append(a["name"])
    rec["journal"] = _clean((msg.get("container-title") or [None])[0])
    for field in ("published", "issued", "published-print", "published-online"):
        parts = (msg.get(field) or {}).get("date-parts") or [[None]]
        if parts[0] and parts[0][0]:
            rec["year"] = parts[0][0]
            break
    rec["volume"] = str(msg["volume"]) if msg.get("volume") else None
    rec["issue"] = str(msg["issue"]) if msg.get("issue") else None
    rec["start_page"], rec["end_page"] = _pages(msg.get("page"))
    rec["issn"] = list(msg.get("ISSN") or [])
    rec["publisher"] = msg.get("publisher")
    rec["abstract"] = _clean(msg.get("abstract"))
    return rec


def from_openalex(work: dict) -> dict:
    rec = _empty(normalize_doi(work.get("doi") or ""))
    rec["type"] = OPENALEX_TYPES.get(work.get("type", ""), "GEN")
    rec["title"] = _clean(work.get("title"))
    for a in work.get("authorships") or []:
        name = (a.get("author") or {}).get("display_name")
        if name:
            rec["authors"].append(name)
    source = (work.get("primary_location") or {}).get("source") or {}
    rec["journal"] = source.get("display_name")
    rec["issn"] = list(source.get("issn") or [])
    rec["year"] = work.get("publication_year")
    biblio = work.get("biblio") or {}
    rec["volume"] = biblio.get("volume")
    rec["issue"] = biblio.get("issue")
    rec["start_page"] = biblio.get("first_page")
    rec["end_page"] = biblio.get("last_page")
    return rec


def from_doi_only(doi: str) -> dict:
    return _empty(doi)


def to_ris(records: list[dict]) -> str:
    out: list[str] = []

    def tag(name: str, value) -> None:
        if value not in (None, ""):
            out.append(f"{name}  - {str(value).replace(chr(13), ' ').replace(chr(10), ' ')}")

    for r in records:
        tag("TY", r["type"])
        tag("TI", r["title"])
        for a in r["authors"]:
            tag("AU", a)
        tag("T2", r["journal"])
        tag("PY", r["year"])
        tag("VL", r["volume"])
        tag("IS", r["issue"])
        tag("SP", r["start_page"])
        tag("EP", r["end_page"])
        for issn in r["issn"]:
            tag("SN", issn)
        tag("PB", r["publisher"])
        tag("DO", r["doi"])
        if r["doi"]:
            tag("UR", f"https://doi.org/{r['doi']}")
        tag("AB", r["abstract"])
        out.append("ER  - ")
        out.append("")
    return "\r\n".join(out)


def safe_filename(name: str | None) -> str | None:
    if not name:
        return None
    name = re.sub(r"\.ris$", "", name.strip(), flags=re.I)
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "", name)
    name = name.strip(" .")
    if not name:
        return None
    return name[:100] + ".ris"


def write_ris(records: list[dict], directory: Path, filename: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / filename
    stem, n = path.stem, 2
    while path.exists():
        path = directory / f"{stem} ({n}).ris"
        n += 1
    path.write_text(to_ris(records), encoding="utf-8", newline="")
    return path
