"""Live smoke test: start the atjournal server over stdio and call its tools.

Run from the project root:  uv run python scripts/smoke.py
Uses the real OpenAlex and Crossref APIs (needs internet).
"""

from __future__ import annotations

import json
import os
import sys

import anyio
from mcp import Client, StdioServerParameters

DOIS = [
    "10.31004/obsesi.v5i2.788",  # OpenAlex, SINTA 4
    "https://doi.org/10.36457/gizindo.v44i1.535",  # Gizi Indonesia, SINTA 2
    "10.1038/nature12373",  # international
    "10.9999/palsu.123",  # fake, must be verified=false
]


async def main() -> int:
    server = StdioServerParameters(
        command=sys.executable,
        args=["-m", "atjournal.server"],
        env={k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "CONTACT_EMAIL", "OPENALEX_API_KEY", "ATJOURNAL_DATA_DIR", "LOCALAPPDATA", "XDG_DATA_HOME")},
    )
    async with Client(server) as client:
        print("Server:", client.server_info.name if client.server_info else "?")
        print("Tools:", [t.name for t in (await client.list_tools()).tools])

        res = await client.call_tool("peringkat_artikel", {"dois": DOIS})
        data = res.structured_content or {}
        for r in data.get("results", []):
            print(json.dumps({k: r.get(k) for k in ("doi", "verified", "journal", "year", "sinta", "scopus_quartile", "reason")}, ensure_ascii=False))
        for note in data.get("notes", []):
            print("NOTE:", note)

        res = await client.call_tool("cek_jurnal", {"nama_atau_issn": "Jurnal Manajemen dan Pelayanan Farmasi"})
        print("cek_jurnal:", json.dumps((res.structured_content or {}).get("journals"), ensure_ascii=False))

    results = data.get("results", [])
    fake_ok = any(r["doi"] == "10.9999/palsu.123" and r["verified"] is False for r in results)
    real_ok = sum(1 for r in results if r.get("verified")) == 3
    print("PASS" if fake_ok and real_ok else "FAIL")
    return 0 if fake_ok and real_ok else 1


if __name__ == "__main__":
    sys.exit(anyio.run(main))
