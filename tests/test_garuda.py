from pathlib import Path

import httpx
import pytest
import respx

from atjournal import garuda
from atjournal.cache import Store
from atjournal.config import Settings
from atjournal.service import Ranker

HTML = (Path(__file__).parent / "fixtures" / "garuda_search.html").read_text(encoding="utf-8")


def test_parse_reads_each_article():
    items = garuda.parse_results(HTML)
    assert len(items) == 2
    first = items[0]
    assert first["title"].startswith("PENGARUH PEMBERIAN MAKANAN PENDAMPING ASI")
    assert ": PENGARUH" not in first["title"]  # Garuda repeats the title as subtitle
    assert first["authors"] == ["Mertisa Dwi Klevina", "Irmawati Mathar"]
    assert first["journal"] == "PROFESSIONAL HEALTH JOURNAL Vol. 5 No. 1 (2023): Desember"
    assert first["year"] == 2023
    assert first["publisher"].startswith("Pusat Penelitian")
    assert first["doi"] == "10.54832/phj.v5i1.623"
    assert first["pdf_url"].endswith("/download/623/327")
    assert first["url"] == "https://garuda.kemdiktisaintek.go.id/documents/detail/5621574"
    assert 0 < len(first["abstract"]) <= 400
    assert items[1]["doi"] == "10.20473/amnt.v6i1sp.2022.32-37"
    assert items[1]["year"] == 2022


def test_dedupe_title_keeps_distinct_subtitles():
    assert garuda._dedupe_title("Judul A: Judul A") == "Judul A"
    assert garuda._dedupe_title("Judul A : judul a") == "Judul A"
    assert garuda._dedupe_title("Judul A: Sub B") == "Judul A: Sub B"


def make_ranker(tmp_path, client):
    settings = Settings(data_dir=tmp_path, contact_email="a@b.id", openalex_api_key="")
    return Ranker(settings, Store(tmp_path / "db.sqlite3"), client)


@respx.mock
async def test_search_is_cached(tmp_path):
    route = respx.get(garuda.SEARCH_URL).mock(return_value=httpx.Response(200, text=HTML))
    async with httpx.AsyncClient(headers={"User-Agent": "atjournal/0.1 mailto:a@b.id"}) as client:
        ranker = make_ranker(tmp_path, client)
        first = await ranker.search_garuda("stunting balita")
        second = await ranker.search_garuda("  Stunting   Balita ")
    assert route.call_count == 1
    assert route.calls[0].request.url.params["q"] == "stunting balita"
    assert "mailto" not in route.calls[0].request.headers["user-agent"]
    assert len(first["results"]) == 2 and second["results"] == first["results"]


@respx.mock
async def test_search_reports_unreachable_site(tmp_path):
    respx.get(garuda.SEARCH_URL).mock(return_value=httpx.Response(503))
    async with httpx.AsyncClient() as client:
        result = await make_ranker(tmp_path, client).search_garuda("stunting balita")
    assert result["results"] == [] and "tidak bisa dihubungi" in result["error"]


async def test_search_rejects_short_query(tmp_path):
    async with httpx.AsyncClient() as client:
        result = await make_ranker(tmp_path, client).search_garuda("ab")
    assert result["results"] == [] and "minimal 3" in result["error"]


@respx.mock
async def test_empty_page_is_not_cached(tmp_path):
    route = respx.get(garuda.SEARCH_URL).mock(return_value=httpx.Response(200, text="<html>maintenance</html>"))
    async with httpx.AsyncClient() as client:
        ranker = make_ranker(tmp_path, client)
        assert (await ranker.search_garuda("stunting balita"))["results"] == []
        await ranker.search_garuda("stunting balita")
    assert route.call_count == 2
