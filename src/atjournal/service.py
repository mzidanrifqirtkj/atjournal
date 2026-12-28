"""Combine metadata lookups, SINTA labels and SJR quartiles into one result per DOI."""

from __future__ import annotations

import asyncio
from datetime import date
from typing import Any

import httpx

from . import garuda
from . import metadata as md
from . import ris
from .cache import Store
from .config import Settings
from .sjr import SjrIndex, normalize_issn

THIRTY_DAYS = 30 * 24 * 3600
ONE_DAY = 24 * 3600
MAX_DOIS = 50
# Whole-call time budget, so a tool call finishes before the MCP client gives up.
TOOL_BUDGET_SECONDS = 40.0


class OutOfTime(Exception):
    pass


async def run_limited(func, keys: list, limit: int, budget: float) -> dict:
    """Run func(key) for every key, `limit` at a time, within `budget` seconds.

    Returns {key: result or exception}. Keys still running when the budget ends
    map to an OutOfTime instance.
    """
    sem = asyncio.Semaphore(limit)

    async def one(key):
        async with sem:
            return await func(key)

    tasks = {key: asyncio.create_task(one(key)) for key in keys}
    if tasks:
        await asyncio.wait(tasks.values(), timeout=budget)
    out = {}
    for key, task in tasks.items():
        if not task.done():
            task.cancel()
            out[key] = OutOfTime()
        elif task.exception() is not None:
            out[key] = task.exception()
        else:
            out[key] = task.result()
    return out


def _sinta_label(level: int | None) -> str | None:
    return f"S{level}" if level else None


def _sjr_fields(sjr: SjrIndex, issns: list[str], title: str | None) -> dict:
    # Title matching is only a fallback for records without ISSNs: a journal whose
    # ISSNs are not in SJR must not inherit the quartile of a same-named journal.
    if issns:
        hit = sjr.lookup(issns)
    else:
        hit = sjr.lookup_title(title) if title else None
    return {
        "scopus_quartile": hit["quartile"] if hit else None,
        "sjr_score": hit["sjr"] if hit else None,
        "sjr_year": hit["year"] if hit else None,
    }


class Ranker:
    def __init__(self, settings: Settings, store: Store, client: httpx.AsyncClient):
        self.settings = settings
        self.store = store
        self.client = client
        self.sjr = SjrIndex(store)

    async def _source_for_issns(self, issns: list[str]) -> dict | None:
        for issn in issns:
            key = f"source:{issn}"
            cached = self.store.get(key, THIRTY_DAYS)
            if cached:
                return cached
            if cached is not None:  # cached miss: try the journal's other ISSNs
                continue
            source = await md.openalex_source_by_issn(self.client, self.settings, issn)
            self.store.put(key, source or {})
            if source:
                return source
        return None

    def _crossref_limit(self) -> int:
        # Crossref's public pool allows one concurrent request; the polite pool
        # (requests carrying a contact email) allows a few more.
        return 3 if self.settings.contact_email else 1

    def _notes(self) -> list[str]:
        notes = []
        if not self.sjr.loaded:
            notes.append(
                "Data kuartil Scopus (SJR) belum diimpor, jadi kolom scopus_quartile kosong. "
                "Jalankan atjournal-import-sjr dengan file CSV dari scimagojr.com."
            )
        return notes

    def _from_openalex(self, doi: str, work: dict) -> dict:
        loc = work.get("primary_location") or {}
        source = loc.get("source") or {}
        issns = source.get("issn") or []
        oa = work.get("open_access") or {}
        result = {
            "doi": doi,
            "verified": True,
            "verified_by": "OpenAlex",
            "title": work.get("title"),
            "year": work.get("publication_year"),
            "journal": source.get("display_name"),
            "issn": issns,
            "sinta": _sinta_label(md.sinta_level(source.get("listed_in"))),
            "is_open_access": bool(oa.get("is_oa")),
            "link": f"https://doi.org/{doi}",
            "free_pdf_or_page": oa.get("oa_url") or loc.get("pdf_url"),
            "warning": "Jurnal ini dicurigai dibajak (hijacked journal)." if source.get("is_suspected_hijacked") else None,
        }
        result.update(_sjr_fields(self.sjr, issns, source.get("display_name")))
        return result

    async def _from_crossref(self, doi: str) -> dict:
        work = await md.crossref_work(self.client, self.settings, doi)
        if work is None:
            # Not every DOI is registered with Crossref (DataCite, mEDRA, JaLC...).
            if await md.doi_registered(self.client, doi):
                return {
                    "doi": doi,
                    "verified": True,
                    "verified_by": "doi.org",
                    "title": None,
                    "year": None,
                    "journal": None,
                    "issn": [],
                    "sinta": None,
                    "scopus_quartile": None,
                    "sjr_score": None,
                    "sjr_year": None,
                    "is_open_access": None,
                    "link": f"https://doi.org/{doi}",
                    "free_pdf_or_page": None,
                    "warning": "DOI terdaftar, tetapi bukan di Crossref/OpenAlex (sering berupa dataset atau repositori). Data jurnal dan peringkat tidak tersedia.",
                }
            return {
                "doi": doi,
                "verified": False,
                "reason": "DOI tidak terdaftar di doi.org, OpenAlex, maupun Crossref. Jangan tampilkan artikel ini.",
            }
        issns = work.get("ISSN") or []
        journal = (work.get("container-title") or [None])[0]
        source = await self._source_for_issns(issns)
        year = None
        for field in ("published", "issued", "published-print", "published-online"):
            parts = (work.get(field) or {}).get("date-parts") or [[None]]
            if parts[0] and parts[0][0]:
                year = parts[0][0]
                break
        result = {
            "doi": doi,
            "verified": True,
            "verified_by": "Crossref",
            "title": (work.get("title") or [None])[0],
            "year": year,
            "journal": (source or {}).get("display_name") or journal,
            "issn": issns,
            "sinta": _sinta_label(md.sinta_level((source or {}).get("listed_in"))),
            "is_open_access": None,
            "link": f"https://doi.org/{doi}",
            "free_pdf_or_page": None,
            "warning": "Jurnal ini dicurigai dibajak (hijacked journal)." if (source or {}).get("is_suspected_hijacked") else None,
        }
        result.update(_sjr_fields(self.sjr, issns, journal))
        return result

    async def rank_articles(self, dois: list[str]) -> dict[str, Any]:
        results: list[dict] = []
        normalized: list[str] = []
        for raw in dois[:MAX_DOIS]:
            doi = md.normalize_doi(raw)
            if doi is None:
                results.append({"doi": raw, "verified": False, "reason": "Format DOI tidak valid."})
            elif doi not in normalized:
                normalized.append(doi)

        pending = []
        by_doi: dict[str, dict] = {}
        for doi in normalized:
            cached = self.store.get(f"work:{doi}", THIRTY_DAYS) or self.store.get(f"miss:{doi}", ONE_DAY)
            if cached is not None:
                by_doi[doi] = cached
            else:
                pending.append(doi)

        try:
            works = await md.openalex_works(self.client, self.settings, pending) if pending else {}
        except md.LookupFailed:
            works = {}
        fallback = [d for d in pending if d not in works]
        crossref = await run_limited(self._from_crossref, fallback, self._crossref_limit(), TOOL_BUDGET_SECONDS)
        for doi in pending:
            if doi in works:
                item = self._from_openalex(doi, works[doi])
            else:
                item = crossref[doi]
            if isinstance(item, BaseException):
                why = "waktu habis" if isinstance(item, OutOfTime) else str(item)
                item = {
                    "doi": doi,
                    "verified": None,
                    "reason": f"Server data sedang tidak bisa dihubungi ({why}). Coba lagi nanti; jangan anggap palsu.",
                }
            if item.get("verified"):
                self.store.put(f"work:{doi}", item)
            elif item.get("verified") is False:
                self.store.put(f"miss:{doi}", item)
            by_doi[doi] = item

        for doi in normalized:
            item = dict(by_doi[doi])
            if item.get("verified"):
                # SJR data may have been imported after the item was cached.
                item.update(_sjr_fields(self.sjr, item.get("issn") or [], item.get("journal")))
            results.append(item)

        out: dict[str, Any] = {"results": results}
        if len(dois) > MAX_DOIS:
            out["notes_extra"] = f"Hanya {MAX_DOIS} DOI pertama yang diperiksa."
        notes = self._notes()
        notes.append(
            "sinta=null berarti jurnal tidak tercatat sebagai SINTA di OpenAlex, bukan pasti tidak terakreditasi. "
            "Untuk kepastian, cek sinta.kemdiktisaintek.go.id."
        )
        out["notes"] = notes
        return out

    async def related_articles(self, doi: str, direction: str, limit: int = 10) -> dict[str, Any]:
        """Articles citing ("mengutip") or cited by ("referensi") one article, with labels."""
        norm = md.normalize_doi(doi)
        if norm is None:
            return {"doi": doi, "results": [], "error": "Format DOI tidak valid."}
        if direction not in ("mengutip", "referensi"):
            return {"doi": norm, "results": [], "error": 'arah harus "mengutip" atau "referensi".'}
        limit = max(1, min(limit, 25))
        key = f"related:{direction}:{limit}:{norm}"
        dois = self.store.get(key, THIRTY_DAYS)
        if dois is None:
            try:
                dois = await md.openalex_related_dois(self.client, self.settings, norm, direction == "mengutip", limit)
            except md.LookupFailed as exc:
                return {"doi": norm, "results": [], "error": f"OpenAlex tidak bisa dihubungi ({exc}). Coba lagi nanti."}
            if dois is None:
                return {"doi": norm, "results": [], "error": "Artikel ini tidak ada di OpenAlex, jadi daftar sitasinya tidak tersedia."}
            self.store.put(key, dois)
        ranked = await self.rank_articles(dois) if dois else {"results": []}
        return {"doi": norm, "arah": direction, **ranked}

    async def search_garuda(self, query: str, page: int = 1) -> dict[str, Any]:
        q = " ".join(query.split()).lower()
        if len(q) < 3:
            return {"query": query, "results": [], "error": "Kata kunci minimal 3 huruf."}
        page = max(1, page)
        key = f"garuda:{page}:{q}"
        results = self.store.get(key, ONE_DAY)
        if results is None:
            try:
                results = await garuda.search(self.client, q, page)
            except md.LookupFailed as exc:
                return {"query": q, "results": [], "error": f"Garuda tidak bisa dihubungi ({exc}). Lanjutkan dengan sumber lain."}
            if results:  # an empty page may be a maintenance or anti-bot page; retry next time
                self.store.put(key, results)
        return {
            "query": q,
            "page": page,
            "results": results,
            "note": "Hasil Garuda belum diverifikasi: masukkan DOI-nya ke peringkat_artikel. "
            "Artikel tanpa DOI, atau yang DOI-nya verified=false, hanya boleh ditampilkan dengan label "
            '"belum terverifikasi" dan link Garuda (url), tanpa menyebut DOI-nya.',
        }

    async def check_journal(self, query: str) -> dict[str, Any]:
        issn = normalize_issn(query)
        if issn:
            formatted = f"{issn[:4]}-{issn[4:]}"
            source = await self._source_for_issns([formatted])
            sources = [source] if source else []
        else:
            sources = await md.openalex_source_search(self.client, self.settings, query)
        journals = []
        for s in sources:
            issns = s.get("issn") or []
            item = {
                "journal": s.get("display_name"),
                "issn": issns,
                "sinta": _sinta_label(md.sinta_level(s.get("listed_in"))),
                "in_doaj": s.get("is_in_doaj"),
                "warning": "Jurnal ini dicurigai dibajak (hijacked journal)." if s.get("is_suspected_hijacked") else None,
            }
            item.update(_sjr_fields(self.sjr, issns, s.get("display_name")))
            journals.append(item)
        if issn and not journals:
            hit = self.sjr.lookup([issn])
            if hit:
                journals.append({"journal": None, "issn": [query], "sinta": None, **{
                    "scopus_quartile": hit["quartile"], "sjr_score": hit["sjr"], "sjr_year": hit["year"]}})
        out: dict[str, Any] = {"query": query, "journals": journals}
        if not journals:
            out["reason"] = "Jurnal tidak ditemukan. Coba nama lengkap atau ISSN."
        out["notes"] = self._notes()
        return out



    async def _citation_record(self, doi: str) -> dict:
        """Crossref first (richest bibliographic data), then doi.org for other agencies."""
        msg = await md.crossref_work(self.client, self.settings, doi)
        if msg is not None:
            return {"record": ris.from_crossref(msg), "source": "Crossref"}
        if await md.doi_registered(self.client, doi):
            return {"record": None, "source": "doi.org"}
        return {"record": None, "source": None}

    async def export_citations(self, dois: list[str], filename: str | None = None) -> dict[str, Any]:
        normalized: list[str] = []
        failed: list[dict] = []
        for raw in dois[:MAX_DOIS]:
            doi = md.normalize_doi(raw)
            if doi is None:
                failed.append({"doi": raw, "reason": "Format DOI tidak valid."})
            elif doi not in normalized:
                normalized.append(doi)

        found = await run_limited(
            self._citation_record, normalized, self._crossref_limit(), TOOL_BUDGET_SECONDS
        )

        # Anything Crossref could not supply (unknown, unreachable, out of time):
        # try OpenAlex in one batch before settling for a DOI-only entry.
        missing = [d for d in normalized if isinstance(found[d], BaseException) or found[d]["record"] is None]
        try:
            oa = await md.openalex_works(self.client, self.settings, missing, select=md.CITATION_FIELDS) if missing else {}
        except md.LookupFailed:
            oa = {}

        records: list[dict] = []
        incomplete: list[str] = []
        for doi in normalized:
            res = found[doi]
            if not isinstance(res, BaseException) and res["record"] is not None:
                records.append(res["record"])
            elif doi in oa:
                records.append(ris.from_openalex(oa[doi]))
            elif isinstance(res, BaseException):
                why = "waktu habis" if isinstance(res, OutOfTime) else str(res)
                failed.append({"doi": doi, "reason": f"Server data tidak bisa dihubungi ({why}). Coba lagi nanti."})
            elif res["source"] == "doi.org":
                records.append(ris.from_doi_only(doi))
                incomplete.append(doi)
            else:
                failed.append({"doi": doi, "reason": "DOI tidak terdaftar. Tidak dimasukkan ke file."})

        out: dict[str, Any] = {"saved": len(records), "failed": failed}
        if not records:
            out["file"] = None
            out["reason"] = "Tidak ada artikel yang bisa disimpan."
            return out
        name = ris.safe_filename(filename) or f"sitasi-atjournal-{date.today().isoformat()}.ris"
        path = ris.write_ris(records, self.settings.export_dir, name)
        out["file"] = str(path)
        if incomplete:
            out["incomplete"] = incomplete
            out["incomplete_note"] = (
                "Data lengkap DOI ini tidak tersedia; di file hanya ada DOI dan link. "
                "Setelah diimpor, gunakan fitur 'cari berdasarkan DOI' di Mendeley/Zotero untuk melengkapinya."
            )
        out["how_to_import"] = {
            "Mendeley": "Buka Mendeley Reference Manager, klik Add new, pilih Import library, lalu pilih file .ris ini.",
            "Zotero": "Buka Zotero, klik menu File, pilih Import, lalu pilih file .ris ini.",
        }
        if len(dois) > MAX_DOIS:
            out["notes_extra"] = f"Hanya {MAX_DOIS} DOI pertama yang disimpan."
        return out
