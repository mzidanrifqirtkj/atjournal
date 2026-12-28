import json
from pathlib import Path

import httpx
import respx

from atjournal.cache import Store
from atjournal.config import Settings
from atjournal.service import Ranker

WORKS = json.loads((Path(__file__).parent / "fixtures" / "openalex_works.json").read_text())
SEED = "10.1000/seed.1"
KNOWN = WORKS["results"][0]["doi"].removeprefix("https://doi.org/")


def make_ranker(tmp_path, client):
    settings = Settings(data_dir=tmp_path, contact_email="", openalex_api_key="")
    return Ranker(settings, Store(tmp_path / "db.sqlite3"), client)


def works_route(request):
    flt = request.url.params["filter"]
    if flt.startswith("cites:"):
        assert flt == "cites:W42" and request.url.params["sort"] == "cited_by_count:desc"
        return httpx.Response(200, json={"results": [{"doi": f"https://doi.org/{KNOWN}"}, {"doi": None}]})
    if flt.startswith("cited_by:"):
        return httpx.Response(200, json={"results": []})
    return httpx.Response(200, json=WORKS)  # doi:... batch from rank_articles


@respx.mock
async def test_citing_articles_are_ranked_and_cached(tmp_path):
    seed = respx.get(f"https://api.openalex.org/works/doi:{SEED}").mock(
        return_value=httpx.Response(200, json={"id": "https://openalex.org/W42"})
    )
    respx.get("https://api.openalex.org/works").mock(side_effect=works_route)
    respx.get("https://api.openalex.org/sources/issn:2549-8959").mock(return_value=httpx.Response(404))
    respx.route(host="api.openalex.org", path__startswith="/sources/").mock(return_value=httpx.Response(404))
    async with httpx.AsyncClient() as client:
        ranker = make_ranker(tmp_path, client)
        out = await ranker.related_articles(SEED, "mengutip")
        again = await ranker.related_articles(f"https://doi.org/{SEED}", "mengutip")
    assert out["arah"] == "mengutip"
    assert [r["doi"] for r in out["results"]] == [KNOWN]
    assert out["results"][0]["verified"] is True
    assert again["results"][0]["doi"] == KNOWN
    assert seed.call_count == 1


@respx.mock
async def test_references_empty_list(tmp_path):
    respx.get(f"https://api.openalex.org/works/doi:{SEED}").mock(
        return_value=httpx.Response(200, json={"id": "https://openalex.org/W42"})
    )
    respx.get("https://api.openalex.org/works").mock(side_effect=works_route)
    async with httpx.AsyncClient() as client:
        out = await make_ranker(tmp_path, client).related_articles(SEED, "referensi")
    assert out["results"] == [] and "error" not in out


@respx.mock
async def test_unknown_seed_and_bad_input(tmp_path):
    respx.get(f"https://api.openalex.org/works/doi:{SEED}").mock(return_value=httpx.Response(404))
    async with httpx.AsyncClient() as client:
        ranker = make_ranker(tmp_path, client)
        missing = await ranker.related_articles(SEED, "mengutip")
        bad_doi = await ranker.related_articles("bukan doi", "mengutip")
        bad_dir = await ranker.related_articles(SEED, "samping")
    assert "tidak ada di OpenAlex" in missing["error"]
    assert "DOI" in bad_doi["error"]
    assert "mengutip" in bad_dir["error"]


@respx.mock
async def test_openalex_down(tmp_path):
    respx.get(f"https://api.openalex.org/works/doi:{SEED}").mock(side_effect=httpx.ConnectError("x"))
    async with httpx.AsyncClient() as client:
        out = await make_ranker(tmp_path, client).related_articles(SEED, "mengutip")
    assert out["results"] == [] and "tidak bisa dihubungi" in out["error"]
