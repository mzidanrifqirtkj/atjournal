"""SQLite storage: a small JSON key-value cache with expiry, and the SJR table."""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS kv (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    stored_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS sjr (
    issn TEXT NOT NULL,
    title TEXT NOT NULL,
    quartile TEXT,
    sjr REAL,
    year INTEGER,
    PRIMARY KEY (issn)
);
CREATE INDEX IF NOT EXISTS sjr_title ON sjr (title);
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


class Store:
    def __init__(self, path: Path | str):
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(path), check_same_thread=False)
        self.conn.executescript(SCHEMA)

    def get(self, key: str, max_age_seconds: float) -> Any | None:
        row = self.conn.execute(
            "SELECT value, stored_at FROM kv WHERE key = ?", (key,)
        ).fetchone()
        if row is None or time.time() - row[1] > max_age_seconds:
            return None
        return json.loads(row[0])

    def put(self, key: str, value: Any) -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO kv (key, value, stored_at) VALUES (?, ?, ?)",
            (key, json.dumps(value), time.time()),
        )
        self.conn.commit()

    def set_meta(self, key: str, value: str) -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)", (key, value)
        )
        self.conn.commit()

    def get_meta(self, key: str) -> str | None:
        row = self.conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
        return row[0] if row else None
