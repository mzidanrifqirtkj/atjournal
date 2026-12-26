import json
from pathlib import Path

from atjournal.ris import from_crossref, from_openalex, safe_filename, to_ris, write_ris

FIX = Path(__file__).parent / "fixtures"


def crossref_msg():
    return json.loads((FIX / "crossref_work.json").read_text())["message"]


def test_from_crossref_maps_fields():
    rec = from_crossref(crossref_msg())
    assert rec["type"] == "JOUR"
    assert rec["title"].startswith("SEBUAH ALTERNATIF")
    assert rec["authors"][0] == "Wardani, Zenderi"
    assert rec["journal"] == "GIZI INDONESIA"
    assert rec["year"] == 2021
    assert rec["volume"] == "44" and rec["issue"] == "1"
    assert rec["start_page"] == "21" and rec["end_page"] == "30"
    assert rec["doi"] == "10.36457/gizindo.v44i1.535"
    assert "<jats:p>" not in (rec["abstract"] or "")
    assert rec["abstract"].startswith("The proportion of stunting")


def test_from_crossref_type_mapping_and_markup():
    msg = {
        "type": "proceedings-article",
        "title": ["Deep <i>learning</i> &amp; rice"],
        "author": [{"name": "WHO Consortium"}, {"given": "Ana", "family": "Lee"}],
        "DOI": "10.1000/X",
        "page": "7",
    }
    rec = from_crossref(msg)
    assert rec["type"] == "CPAPER"
    assert rec["title"] == "Deep learning & rice"
    assert rec["authors"] == ["WHO Consortium", "Lee, Ana"]
    assert rec["start_page"] == "7" and rec["end_page"] is None
    assert rec["doi"] == "10.1000/x"


def test_from_openalex_fallback():
    work = {
        "doi": "https://doi.org/10.1000/OA.1",
        "title": "Judul OpenAlex",
        "publication_year": 2023,
        "type": "article",
        "authorships": [{"author": {"display_name": "Budi Santoso"}}],
        "biblio": {"volume": "5", "issue": "2", "first_page": "10", "last_page": "20"},
        "primary_location": {"source": {"display_name": "Jurnal X", "issn": ["1234-5678"]}},
    }
    rec = from_openalex(work)
    assert rec["type"] == "JOUR"
    assert rec["authors"] == ["Budi Santoso"]
    assert rec["journal"] == "Jurnal X" and rec["issn"] == ["1234-5678"]
    assert (rec["volume"], rec["issue"], rec["start_page"], rec["end_page"]) == ("5", "2", "10", "20")
    assert rec["doi"] == "10.1000/oa.1"


def test_to_ris_format():
    text = to_ris([from_crossref(crossref_msg())])
    lines = text.split("\r\n")
    assert lines[0] == "TY  - JOUR"
    assert "AU  - Wardani, Zenderi" in lines
    assert "T2  - GIZI INDONESIA" in lines
    assert "PY  - 2021" in lines
    assert "SP  - 21" in lines and "EP  - 30" in lines
    assert "DO  - 10.36457/gizindo.v44i1.535" in lines
    assert "UR  - https://doi.org/10.36457/gizindo.v44i1.535" in lines
    assert lines[-2] == "ER  - "
    assert all("\n" not in l for l in lines)


def test_safe_filename():
    assert safe_filename("stunting balita") == "stunting balita.ris"
    assert safe_filename("../../etc/passwd") == "etcpasswd.ris"
    assert safe_filename('a<b>:"c|?*.ris') == "abc.ris"
    assert safe_filename("") is None
    assert safe_filename("...") is None


def test_write_ris_does_not_overwrite(tmp_path):
    rec = from_crossref(crossref_msg())
    p1 = write_ris([rec], tmp_path, "sitasi.ris")
    p2 = write_ris([rec], tmp_path, "sitasi.ris")
    assert p1.name == "sitasi.ris"
    assert p2.name == "sitasi (2).ris"
    assert p1.read_text(encoding="utf-8").startswith("TY  - JOUR")
