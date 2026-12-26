
## Perubahan saat implementasi (2026-12-26)

- **SINTA dari OpenAlex, bukan scraping.** Situs SINTA menolak akses otomatis (HTTP 403). OpenAlex menyimpan label SINTA di field `listed_in` sumber jurnal (mis. `sinta-s2`), jadi `sinta.py` tidak dibuat. `sinta=null` berarti tidak tercatat di OpenAlex, bukan pasti tidak terakreditasi.
- **SJR diimpor manual.** scimagojr.com memblokir unduhan otomatis (Cloudflare). CSV diunduh lewat browser lalu diimpor dengan `atjournal-import-sjr <file>`.
- **mcp SDK 2.x** (`MCPServer`) dipakai untuk atjournal.
- **paper-search-mcp 0.1.4 rusak dengan mcp 2.x** (memakai `mcp.server.fastmcp`). Harus dipasang dengan `uv tool install paper-search-mcp --with "mcp<2" --force`. Script install Windows wajib memakai pin ini.
- **OpenAlex API key** opsional (`OPENALEX_API_KEY`). Tanpa kunci, kuota harian gratis dibagi per alamat IP.
