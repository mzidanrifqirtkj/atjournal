import json
from pathlib import Path

import httpx
import pytest
import respx

from atjournal.cache import Store
from atjournal.config import Settings
from atjournal.metadata import normalize_doi, sinta_level
from atjournal.service import Ranker
from atjournal.sjr import import_csv

FIX = Path(__file__).parent / "fixtures"
OA_DOI = "10.31004/obsesi.v5i2.788"
CR_DOI = "10.36457/gizindo.v44i1.535"
FAKE = "10.9999/palsu.123"


def load(name):
    return json.loads((FIX / name).read_text())


@pytest.fixture
def settings(tmp_path):
    return Settings(data_dir=tmp_path, contact_email="", openalex_api_key="")


@pytest.fixture
def store():
    return Store(":memory:")


@pytest.fixture
async def ranker(settings, store):
    async with httpx.AsyncClient() as client:
        yield Ranker(settings, store, client)


def test_normalize_doi():
    assert normalize_doi("https://doi.org/10.1000/ABC.1") == "10.1000/abc.1"
    assert normalize_doi("doi: 10.1000/x") == "10.1000/x"
    assert normalize_doi("bukan doi") is None


def test_sinta_level():
    assert sinta_level(["doaj", "sinta-s2"]) == 2
    assert sinta_level(["medline"]) is None
    assert sinta_level(None) is None


def mock_apis(openalex_results):
    respx.get("https://api.openalex.org/works").mock(
        return_value=httpx.Response(200, json={"results": openalex_results})
    )
    respx.get(f"https://api.crossref.org/works/{CR_DOI}").mock(
        return_value=httpx.Response(200, json=load("crossref_work.json"))
    )
    respx.get(f"https://api.crossref.org/works/{FAKE}").mock(return_value=httpx.Response(404))
    respx.get(f"https://doi.org/api/handles/{FAKE}").mock(return_value=httpx.Response(404, json={"responseCode": 100}))
    respx.get("https://api.openalex.org/sources/issn:2528-5874").mock(
        return_value=httpx.Response(200, json=load("openalex_source.json"))
    )


@respx.mock
async def test_rank_mixed_dois(ranker, store):
    import_csv(FIX / "scimagojr_2024_sample.csv", store)
    mock_apis(load("openalex_works.json")["results"])
    out = await ranker.rank_articles([OA_DOI, f"https://doi.org/{CR_DOI}", FAKE, "xyz"])
    by = {r["doi"]: r for r in out["results"]}

    oa = by[OA_DOI]
    assert oa["verified"] is True and oa["verified_by"] == "OpenAlex"
    assert oa["sinta"] == "S4"
    assert oa["is_open_access"] is True
    assert oa["link"] == f"https://doi.org/{OA_DOI}"

    cr = by[CR_DOI]
    assert cr["verified"] is True and cr["verified_by"] == "Crossref"
    assert cr["sinta"] == "S2"
    assert cr["year"] == 2021

    assert by[FAKE]["verified"] is False
    assert by["xyz"]["verified"] is False
    assert not any("belum diimpor" in n for n in out["notes"])


@respx.mock
async def test_sjr_quartile_attached(ranker, store):
    import_csv(FIX / "scimagojr_2024_sample.csv", store)
    work = {
        "doi": "https://doi.org/10.1000/farmasi.1",
        "title": "Contoh",
        "publication_year": 2023,
        "primary_location": {
            "source": {
                "display_name": "JURNAL MANAJEMEN DAN PELAYANAN FARMASI",
                "issn": ["2088-8139", "2443-2946"],
                "listed_in": ["doaj", "sinta-s2"],
            }
        },
        "open_access": {"is_oa": True, "oa_url": "https://example.org/a.pdf"},
    }
    respx.get("https://api.openalex.org/works").mock(
        return_value=httpx.Response(200, json={"results": [work]})
    )
    out = await ranker.rank_articles(["10.1000/farmasi.1"])
    r = out["results"][0]
    assert r["sinta"] == "S2"
    assert r["scopus_quartile"] == "Q4"
    assert r["sjr_year"] == 2024


@respx.mock
async def test_network_failure_is_not_marked_fake(ranker):
    respx.get("https://api.openalex.org/works").mock(side_effect=httpx.ConnectError("down"))
    respx.get(f"https://api.crossref.org/works/{FAKE}").mock(side_effect=httpx.ConnectError("down"))
    out = await ranker.rank_articles([FAKE])
    r = out["results"][0]
    assert r["verified"] is None
    assert "tidak bisa dihubungi" in r["reason"]
    assert any("belum diimpor" in n for n in out["notes"])


@respx.mock
async def test_results_are_cached(ranker):
    route = respx.get("https://api.openalex.org/works").mock(
        return_value=httpx.Response(200, json=load("openalex_works.json"))
    )
    await ranker.rank_articles([OA_DOI])
    await ranker.rank_articles([OA_DOI])
    assert route.call_count == 1


@respx.mock
async def test_check_journal_by_issn_and_name(ranker):
    respx.get("https://api.openalex.org/sources/issn:2528-5874").mock(
        return_value=httpx.Response(200, json=load("openalex_source.json"))
    )
    out = await ranker.check_journal("2528-5874")
    assert out["journals"][0]["sinta"] == "S2"
    assert out["journals"][0]["journal"] == "Gizi Indonesia"

    respx.get("https://api.openalex.org/sources").mock(
        return_value=httpx.Response(200, json={"results": []})
    )
    out = await ranker.check_journal("jurnal yang tidak ada")
    assert out["journals"] == []
    assert "tidak ditemukan" in out["reason"]


@respx.mock
async def test_cached_issn_miss_falls_through_to_other_issn(ranker, store):
    store.put("source:0436-0265", {})  # first ISSN previously not found
    respx.get("https://api.openalex.org/sources/issn:2528-5874").mock(
        return_value=httpx.Response(200, json=load("openalex_source.json"))
    )
    source = await ranker._source_for_issns(["0436-0265", "2528-5874"])
    assert source["listed_in"] == ["sinta-s2"]
    source = await ranker._source_for_issns(["0436-0265", "2528-5874"])
    assert source["listed_in"] == ["sinta-s2"]


@respx.mock
async def test_title_match_not_used_when_issns_differ(ranker, store):
    import_csv(FIX / "scimagojr_2024_sample.csv", store)
    work = {
        "doi": "https://doi.org/10.1000/copycat.1",
        "title": "x",
        "publication_year": 2024,
        "primary_location": {"source": {"display_name": "Ca-A Cancer Journal for Clinicians", "issn": ["9999-9999"], "listed_in": []}},
        "open_access": {},
    }
    respx.get("https://api.openalex.org/works").mock(return_value=httpx.Response(200, json={"results": [work]}))
    out = await ranker.rank_articles(["10.1000/copycat.1"])
    assert out["results"][0]["scopus_quartile"] is None


@respx.mock
async def test_non_crossref_doi_verified_via_doi_org(ranker):
    doi = "10.5281/zenodo.3242074"
    respx.get("https://api.openalex.org/works").mock(return_value=httpx.Response(200, json={"results": []}))
    respx.get(f"https://api.crossref.org/works/{doi}").mock(return_value=httpx.Response(404))
    respx.get(f"https://doi.org/api/handles/{doi}").mock(
        return_value=httpx.Response(200, json={"responseCode": 1, "handle": doi})
    )
    r = (await ranker.rank_articles([doi]))["results"][0]
    assert r["verified"] is True and r["verified_by"] == "doi.org"


@respx.mock
async def test_fake_doi_cached_only_as_short_lived_miss(ranker, store):
    mock_apis([])
    await ranker.rank_articles([FAKE])
    assert store.get(f"work:{FAKE}", 10**9) is None
    assert store.get(f"miss:{FAKE}", 10**9)["verified"] is False


@respx.mock
async def test_doi_with_hash_is_percent_encoded(ranker):
    respx.get("https://api.openalex.org/works").mock(return_value=httpx.Response(200, json={"results": []}))
    route = respx.get("https://api.crossref.org/works/10.1000/abc%231").mock(return_value=httpx.Response(404))
    respx.get("https://doi.org/api/handles/10.1000/abc%231").mock(return_value=httpx.Response(404, json={"responseCode": 100}))
    r = (await ranker.rank_articles(["10.1000/abc#1"]))["results"][0]
    assert route.called
    assert r["verified"] is False


@pytest.fixture
async def exporter(tmp_path, store):
    s = Settings(data_dir=tmp_path, contact_email="", openalex_api_key="", export_dir=tmp_path / "Downloads")
    async with httpx.AsyncClient() as client:
        yield Ranker(s, store, client)


@respx.mock
async def test_export_citations_writes_ris(exporter, tmp_path):
    datacite = "10.5281/zenodo.3242074"
    oa_only = "10.1000/oa.1"
    respx.get(f"https://api.crossref.org/works/{CR_DOI}").mock(
        return_value=httpx.Response(200, json=load("crossref_work.json"))
    )
    for d in (FAKE, datacite, oa_only):
        respx.get(f"https://api.crossref.org/works/{d}").mock(return_value=httpx.Response(404))
    respx.get(f"https://doi.org/api/handles/{FAKE}").mock(return_value=httpx.Response(404, json={"responseCode": 100}))
    respx.get(f"https://doi.org/api/handles/{datacite}").mock(return_value=httpx.Response(200, json={"responseCode": 1}))
    respx.get(f"https://doi.org/api/handles/{oa_only}").mock(return_value=httpx.Response(200, json={"responseCode": 1}))
    respx.get("https://api.openalex.org/works").mock(
        return_value=httpx.Response(200, json={"results": [{
            "doi": f"https://doi.org/{oa_only}", "title": "Dari OpenAlex", "publication_year": 2022,
            "type": "article", "authorships": [{"author": {"display_name": "Budi"}}], "biblio": {},
            "primary_location": {"source": {"display_name": "Jurnal X", "issn": []}},
        }]})
    )

    out = await exporter.export_citations([CR_DOI, FAKE, datacite, oa_only, "bukan"], "stunting")
    assert out["saved"] == 3
    assert {f["doi"] for f in out["failed"]} == {FAKE, "bukan"}
    assert out["incomplete"] == [datacite]
    path = Path(out["file"])
    assert path.parent == tmp_path / "Downloads" and path.name == "stunting.ris"
    text = path.read_text(encoding="utf-8")
    assert text.count("ER  - ") == 3
    assert "TI  - Dari OpenAlex" in text
    assert f"DO  - {datacite}" in text
    assert "Mendeley" in out["how_to_import"]


@respx.mock
async def test_export_nothing_valid_writes_no_file(exporter, tmp_path):
    respx.get(f"https://api.crossref.org/works/{FAKE}").mock(return_value=httpx.Response(404))
    respx.get(f"https://doi.org/api/handles/{FAKE}").mock(return_value=httpx.Response(404, json={"responseCode": 100}))
    respx.get("https://api.openalex.org/works").mock(return_value=httpx.Response(200, json={"results": []}))
    out = await exporter.export_citations([FAKE])
    assert out["saved"] == 0 and out["file"] is None
    assert not (tmp_path / "Downloads").exists()


@respx.mock
async def test_export_network_failure_reported(exporter):
    respx.get(f"https://api.crossref.org/works/{CR_DOI}").mock(side_effect=httpx.ConnectError("down"))
    respx.get("https://api.openalex.org/works").mock(return_value=httpx.Response(200, json={"results": []}))
    out = await exporter.export_citations([CR_DOI])
    assert out["saved"] == 0
    assert "tidak bisa dihubungi" in out["failed"][0]["reason"]


@respx.mock
async def test_rate_limited_request_is_retried(exporter, monkeypatch):
    sleeps = []

    async def fake_sleep(seconds):
        sleeps.append(seconds)

    monkeypatch.setattr("atjournal.metadata.asyncio.sleep", fake_sleep)
    respx.get(f"https://api.crossref.org/works/{CR_DOI}").mock(side_effect=[
        httpx.Response(429, headers={"Retry-After": "2"}),
        httpx.Response(503),
        httpx.Response(200, json=load("crossref_work.json")),
    ])
    out = await exporter.export_citations([CR_DOI])
    assert out["saved"] == 1
    assert sleeps == [2.0, 2.0]


@respx.mock
async def test_rate_limit_gives_up_after_max_attempts(exporter, monkeypatch):
    async def fake_sleep(seconds):
        pass

    monkeypatch.setattr("atjournal.metadata.asyncio.sleep", fake_sleep)
    respx.get(f"https://api.crossref.org/works/{CR_DOI}").mock(return_value=httpx.Response(429))
    respx.get("https://api.openalex.org/works").mock(return_value=httpx.Response(200, json={"results": []}))
    out = await exporter.export_citations([CR_DOI])
    assert out["saved"] == 0
    assert "429" in out["failed"][0]["reason"]


OA_CITATION = {
    "doi": f"https://doi.org/{CR_DOI}", "title": "Dari OpenAlex", "publication_year": 2021,
    "type": "article", "authorships": [{"author": {"display_name": "Zenderi Wardani"}}], "biblio": {},
    "primary_location": {"source": {"display_name": "Gizi Indonesia", "issn": []}},
}


@respx.mock
async def test_export_uses_openalex_when_crossref_down(exporter, monkeypatch):
    async def fake_sleep(seconds):
        pass

    monkeypatch.setattr("atjournal.metadata.asyncio.sleep", fake_sleep)
    respx.get(f"https://api.crossref.org/works/{CR_DOI}").mock(return_value=httpx.Response(503))
    respx.get("https://api.openalex.org/works").mock(return_value=httpx.Response(200, json={"results": [OA_CITATION]}))
    out = await exporter.export_citations([CR_DOI])
    assert out["saved"] == 1 and out["failed"] == []
    assert "TI  - Dari OpenAlex" in Path(out["file"]).read_text(encoding="utf-8")


@respx.mock
async def test_invalid_json_affects_only_that_doi(exporter):
    other = "10.1000/rusak.1"
    respx.get(f"https://api.crossref.org/works/{CR_DOI}").mock(
        return_value=httpx.Response(200, json=load("crossref_work.json"))
    )
    respx.get(f"https://api.crossref.org/works/{other}").mock(
        return_value=httpx.Response(200, text="<html>maintenance</html>")
    )
    respx.get("https://api.openalex.org/works").mock(return_value=httpx.Response(200, json={"results": []}))
    out = await exporter.export_citations([CR_DOI, other])
    assert out["saved"] == 1
    assert out["failed"][0]["doi"] == other and "invalid JSON" in out["failed"][0]["reason"]


@respx.mock
async def test_export_stops_at_time_budget(exporter, monkeypatch):
    import asyncio as aio

    monkeypatch.setattr("atjournal.service.TOOL_BUDGET_SECONDS", 0.05)

    async def slow(request):
        await aio.sleep(5)
        return httpx.Response(200, json=load("crossref_work.json"))

    respx.get(f"https://api.crossref.org/works/{CR_DOI}").mock(side_effect=slow)
    respx.get("https://api.openalex.org/works").mock(return_value=httpx.Response(200, json={"results": []}))
    out = await exporter.export_citations([CR_DOI])
    assert out["saved"] == 0
    assert "waktu habis" in out["failed"][0]["reason"]


@respx.mock
async def test_rank_crossref_fallback_respects_budget(ranker, monkeypatch):
    import asyncio as aio

    monkeypatch.setattr("atjournal.service.TOOL_BUDGET_SECONDS", 0.05)

    async def slow(request):
        await aio.sleep(5)
        return httpx.Response(404)

    respx.get("https://api.openalex.org/works").mock(return_value=httpx.Response(200, json={"results": []}))
    respx.get(f"https://api.crossref.org/works/{CR_DOI}").mock(side_effect=slow)
    r = (await ranker.rank_articles([CR_DOI]))["results"][0]
    assert r["verified"] is None and "waktu habis" in r["reason"]
