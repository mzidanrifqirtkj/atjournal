"""HTTP lookups against OpenAlex and Crossref.

Every function returns ``None`` for "this record does not exist" and raises
``LookupFailed`` when the service could not be reached, so callers can tell a
fake DOI apart from a network problem.
"""

from __future__ import annotations

import asyncio
import re
from typing import Any
from urllib.parse import quote

import httpx

from .config import Settings

OPENALEX = "https://api.openalex.org"
CROSSREF = "https://api.crossref.org"
WORK_FIELDS = "doi,title,publication_year,primary_location,open_access"
CITATION_FIELDS = "doi,title,publication_year,type,authorships,biblio,primary_location"
SOURCE_FIELDS = "display_name,issn,issn_l,listed_in,is_suspected_hijacked,is_in_doaj"
BATCH = 50


class LookupFailed(Exception):
    pass


def normalize_doi(value: str) -> str | None:
    value = (value or "").strip()
    value = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:\s*)", "", value, flags=re.I)
    value = value.strip().lower()
    return value if re.match(r"^10\.\d{4,9}/\S+$", value) else None


def sinta_level(listed_in: list[str] | None) -> int | None:
    for tag in listed_in or []:
        m = re.fullmatch(r"sinta-s([1-6])", tag)
        if m:
            return int(m.group(1))
    return None


def _openalex_params(settings: Settings, **params: Any) -> dict:
    if settings.openalex_api_key:
        params["api_key"] = settings.openalex_api_key
    if settings.contact_email:
        params["mailto"] = settings.contact_email
    return params


RETRY_STATUS = {429, 500, 502, 503, 504}
MAX_ATTEMPTS = 4
MAX_WAIT = 10.0


def _retry_delay(resp: httpx.Response, attempt: int) -> float:
    header = resp.headers.get("Retry-After", "")
    try:
        return min(float(header), MAX_WAIT)
    except ValueError:
        return min(1.0 * 2**attempt, MAX_WAIT)


async def _get(client: httpx.AsyncClient, url: str, params: dict | None = None) -> dict | None:
    for attempt in range(MAX_ATTEMPTS):
        try:
            resp = await client.get(url, params=params)
        except httpx.HTTPError as exc:
            raise LookupFailed(f"{url}: {exc.__class__.__name__}") from exc
        if resp.status_code == 404:
            return None
        if resp.status_code == 200:
            try:
                return resp.json()
            except ValueError as exc:  # e.g. an HTML maintenance page served with 200
                raise LookupFailed(f"{url}: invalid JSON response") from exc
        if resp.status_code in RETRY_STATUS and attempt < MAX_ATTEMPTS - 1:
            await asyncio.sleep(_retry_delay(resp, attempt))
            continue
        raise LookupFailed(f"{url}: HTTP {resp.status_code}")
    raise AssertionError("unreachable")


async def openalex_works(
    client: httpx.AsyncClient, settings: Settings, dois: list[str], select: str = WORK_FIELDS
) -> dict[str, dict]:
    """Fetch works by DOI in batches. Returns {normalized_doi: work}."""
    found: dict[str, dict] = {}
    # "|" and "," are separators in OpenAlex filters; such DOIs go to Crossref instead.
    dois = [d for d in dois if "|" not in d and "," not in d]
    for start in range(0, len(dois), BATCH):
        chunk = dois[start : start + BATCH]
        data = await _get(
            client,
            f"{OPENALEX}/works",
            _openalex_params(
                settings,
                filter="doi:" + "|".join(chunk),
                select=select,
                **{"per-page": BATCH},
            ),
        )
        for work in (data or {}).get("results", []):
            doi = normalize_doi(work.get("doi") or "")
            if doi:
                found[doi] = work
    return found


async def crossref_work(client: httpx.AsyncClient, settings: Settings, doi: str) -> dict | None:
    params = {"mailto": settings.contact_email} if settings.contact_email else None
    data = await _get(client, f"{CROSSREF}/works/{quote(doi, safe='/')}", params)
    return data.get("message") if data else None


async def doi_registered(client: httpx.AsyncClient, doi: str) -> bool:
    """True if the DOI exists at doi.org, whichever registration agency issued it."""
    data = await _get(client, f"https://doi.org/api/handles/{quote(doi, safe='/')}", {"type": "URL"})
    return bool(data and data.get("responseCode") == 1)


async def openalex_source_by_issn(
    client: httpx.AsyncClient, settings: Settings, issn: str
) -> dict | None:
    return await _get(
        client,
        f"{OPENALEX}/sources/issn:{issn}",
        _openalex_params(settings, select=SOURCE_FIELDS),
    )


async def openalex_source_search(
    client: httpx.AsyncClient, settings: Settings, name: str, limit: int = 3
) -> list[dict]:
    data = await _get(
        client,
        f"{OPENALEX}/sources",
        _openalex_params(settings, search=name, select=SOURCE_FIELDS, **{"per-page": limit}),
    )
    return (data or {}).get("results", [])


async def openalex_related_dois(
    client: httpx.AsyncClient, settings: Settings, doi: str, cites: bool, limit: int
) -> list[str] | None:
    """DOIs of works that cite the given work (cites=True) or that it cites, most cited first.

    None when the DOI is not in OpenAlex.
    """
    work = await _get(client, f"{OPENALEX}/works/doi:{quote(doi, safe='/')}", _openalex_params(settings, select="id"))
    if not work or not work.get("id"):
        return None
    work_id = work["id"].rsplit("/", 1)[-1]
    data = await _get(
        client,
        f"{OPENALEX}/works",
        _openalex_params(
            settings,
            filter=f"{'cites' if cites else 'cited_by'}:{work_id}",
            sort="cited_by_count:desc",
            select="doi",
            **{"per-page": limit},
        ),
    )
    dois = (normalize_doi(w.get("doi") or "") for w in (data or {}).get("results", []))
    return [d for d in dois if d]
