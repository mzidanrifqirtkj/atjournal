from pathlib import Path

import pytest

from atjournal.cache import Store
from atjournal.sjr import SjrIndex, import_csv, normalize_issn

FIXTURE = Path(__file__).parent / "fixtures" / "scimagojr_2024_sample.csv"


@pytest.fixture
def store():
    return Store(":memory:")


def test_normalize_issn():
    assert normalize_issn("2088-8139") == "20888139"
    assert normalize_issn("2088813x") == "2088813X"
    assert normalize_issn(" 1542-4863 ") == "15424863"
    assert normalize_issn("-") is None
    assert normalize_issn("") is None


def test_import_counts_rows_with_issn(store):
    n = import_csv(FIXTURE, store)
    assert n == 3
    assert store.get_meta("sjr_year") == "2024"


def test_lookup_by_any_issn(store):
    import_csv(FIXTURE, store)
    idx = SjrIndex(store)
    hit = idx.lookup(["2443-2946"])
    assert hit["quartile"] == "Q4"
    assert hit["sjr"] == pytest.approx(0.215)
    assert hit["year"] == 2024
    assert idx.lookup(["0007-9235"])["quartile"] == "Q1"


def test_lookup_miss_returns_none(store):
    import_csv(FIXTURE, store)
    assert SjrIndex(store).lookup(["1111-1111"]) is None


def test_lookup_without_import_reports_missing(store):
    idx = SjrIndex(store)
    assert idx.loaded is False
    assert idx.lookup(["2088-8139"]) is None


def test_reimport_replaces_old_data(store, tmp_path):
    import_csv(FIXTURE, store)
    newer = tmp_path / "scimagojr 2025.csv"
    newer.write_text(
        "Rank;Sourceid;Title;Type;Issn;SJR;SJR Best Quartile\n"
        '1;1;"Jurnal Manajemen dan Pelayanan Farmasi";journal;"20888139";0,4;Q3\n',
        encoding="utf-8",
    )
    import_csv(newer, store)
    idx = SjrIndex(store)
    assert idx.lookup(["2088-8139"])["quartile"] == "Q3"
    assert idx.lookup(["0007-9235"]) is None
    assert store.get_meta("sjr_year") == "2025"


def test_import_without_rows_keeps_old_data(store, tmp_path):
    import_csv(FIXTURE, store)
    empty = tmp_path / "scimagojr kosong.csv"
    empty.write_text("Rank;Sourceid;Title;Type;Issn;SJR;SJR Best Quartile\n", encoding="utf-8")
    with pytest.raises(ValueError):
        import_csv(empty, store)
    assert SjrIndex(store).lookup(["0007-9235"])["quartile"] == "Q1"


@pytest.mark.parametrize("content", [None, "bukan,file,scimago\n1,2,3\n"])
def test_cli_reports_bad_file_without_traceback(tmp_path, monkeypatch, capsys, content):
    from atjournal.sjr import main

    monkeypatch.setenv("ATJOURNAL_DATA_DIR", str(tmp_path / "data"))
    path = tmp_path / "scimagojr.csv"
    if content is not None:
        path.write_text(content, encoding="utf-8")
    assert main([str(path)]) == 1
    out = capsys.readouterr().out
    assert out.startswith("GAGAL") and "Traceback" not in out
