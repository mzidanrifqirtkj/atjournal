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
