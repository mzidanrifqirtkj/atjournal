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
