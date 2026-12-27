"""SCImago Journal Rank (SJR) data: import the CSV export and look up quartiles by ISSN.

The CSV comes from https://www.scimagojr.com/journalrank.php ("Download data").
That site blocks automated downloads, so the file is downloaded by hand in a
browser and imported with the ``atjournal-import-sjr`` command.
"""

from __future__ import annotations

import csv
import io
import re
import sys
from pathlib import Path

from .cache import Store

_ISSN_RE = re.compile(r"^\d{7}[\dX]$")


def normalize_issn(value: str | None) -> str | None:
    if not value:
        return None
    cleaned = value.strip().replace("-", "").upper()
    return cleaned if _ISSN_RE.match(cleaned) else None


def normalize_title(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def _parse_float(value: str) -> float | None:
    value = (value or "").strip().replace(",", ".")
    try:
        return float(value)
    except ValueError:
        return None


def _detect_year(header: list[str], path: Path) -> int | None:
    for col in header:
        m = re.search(r"\((\d{4})\)", col)
        if m:
            return int(m.group(1))
    m = re.search(r"(19|20)\d{2}", path.name)
    return int(m.group(0)) if m else None


def _find_column(header: list[str], *names: str) -> int:
    lowered = [h.strip().lower() for h in header]
    for name in names:
        if name in lowered:
            return lowered.index(name)
    raise ValueError(f"Kolom {names[0]!r} tidak ditemukan di CSV SCImago")


def import_csv(path: Path | str, store: Store) -> int:
    """Replace the SJR table with the rows of a SCImago CSV export. Returns rows stored."""
    path = Path(path)
    text = path.read_text(encoding="utf-8-sig")
    delimiter = ";" if text.split("\n", 1)[0].count(";") >= text.split("\n", 1)[0].count(",") else ","
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    header = next(reader)
    i_title = _find_column(header, "title")
    i_issn = _find_column(header, "issn")
    i_sjr = _find_column(header, "sjr")
    i_q = _find_column(header, "sjr best quartile")
    year = _detect_year(header, path)

    rows = []
    for record in reader:
        if len(record) <= max(i_title, i_issn, i_sjr, i_q):
            continue
        quartile = record[i_q].strip()
        quartile = quartile if re.fullmatch(r"Q[1-4]", quartile) else None
        sjr_value = _parse_float(record[i_sjr])
        title = record[i_title].strip()
        for raw in record[i_issn].split(","):
            issn = normalize_issn(raw)
            if issn:
                rows.append((issn, normalize_title(title), quartile, sjr_value, year))
    if not rows:
        # Keep the previous import rather than replacing it with nothing.
        raise ValueError("CSV SCImago tidak berisi jurnal ber-ISSN")

    with store.conn:
        store.conn.execute("DELETE FROM sjr")
        store.conn.executemany(
            "INSERT OR REPLACE INTO sjr (issn, title, quartile, sjr, year) VALUES (?, ?, ?, ?, ?)",
            rows,
        )
    store.set_meta("sjr_year", str(year) if year else "")
    store.set_meta("sjr_source_file", path.name)
    return len({r[1] for r in rows})


class SjrIndex:
    def __init__(self, store: Store):
        self.store = store

    @property
    def loaded(self) -> bool:
        return self.store.conn.execute("SELECT 1 FROM sjr LIMIT 1").fetchone() is not None

    def _row(self, row) -> dict | None:
        if row is None:
            return None
        return {"quartile": row[0], "sjr": row[1], "year": row[2]}

    def lookup(self, issns: list[str]) -> dict | None:
        for raw in issns:
            issn = normalize_issn(raw)
            if not issn:
                continue
            row = self.store.conn.execute(
                "SELECT quartile, sjr, year FROM sjr WHERE issn = ?", (issn,)
            ).fetchone()
            if row:
                return self._row(row)
        return None

    def lookup_title(self, title: str) -> dict | None:
        row = self.store.conn.execute(
            "SELECT quartile, sjr, year FROM sjr WHERE title = ? LIMIT 1",
            (normalize_title(title),),
        ).fetchone()
        return self._row(row)


def main(argv: list[str] | None = None) -> int:
    """CLI: atjournal-import-sjr <path-to-scimagojr.csv>"""
    from .config import load_settings

    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("Pemakaian: atjournal-import-sjr <file CSV dari scimagojr.com>")
        return 2
    settings = load_settings()
    store = Store(settings.db_path)
    try:
        n = import_csv(args[0], store)
    except (OSError, ValueError, UnicodeDecodeError, csv.Error, StopIteration) as exc:
        print(f"GAGAL: {args[0]} tidak bisa dibaca sebagai CSV SCImago ({exc or type(exc).__name__}).")
        return 1
    print(f"Berhasil mengimpor {n} jurnal (tahun data: {store.get_meta('sjr_year') or 'tidak diketahui'}).")
    print(f"Database: {settings.db_path}")
    return 0
