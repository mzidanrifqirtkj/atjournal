# atjournal

MCP server that verifies article DOIs and labels journals with SINTA and SJR (Scopus) rankings. Used together with [paper-search-mcp](https://github.com/openags/paper-search-mcp) in Claude Desktop or Claude Code.

## Tools

- `peringkat_artikel(dois)`: verify DOIs (OpenAlex, Crossref, doi.org) and return journal, SINTA level, Scopus quartile, open-access links.
- `cek_jurnal(nama_atau_issn)`: SINTA and Scopus label for one journal.
- `cari_garuda(kata_kunci, halaman?)`: search Garuda (garuda.kemdiktisaintek.go.id), the Indonesian national index, by title; results still go through `peringkat_artikel`.
- `artikel_terkait(doi, arah?, jumlah?)`: articles citing (`mengutip`) or cited by (`referensi`) one article, from OpenAlex, already verified and labelled.
- `simpan_sitasi(dois, nama_file?)`: write a `.ris` citation file to the Downloads folder, for import into Mendeley, Zotero or EndNote.
- `panduan_cari_artikel()`: return the search workflow. The same text is sent as the server's MCP instructions; the tool exists because Claude Desktop may not pass those instructions to the model.

## Install on Windows (Claude Desktop)

Copy this folder to the laptop, put the SCImago CSV (`scimagojr 2025.csv`, downloaded by hand from scimagojr.com) next to `pyproject.toml`, quit Claude Desktop, then double-click `install\pasang.bat`. It installs uv, paper-search-mcp and atjournal as uv tools, imports the CSV, and registers both servers in `claude_desktop_config.json` with `atjournal-setup-desktop`. Re-running it is safe.

Guides, in Indonesian: `install/PANDUAN-PEMASANGAN.md` for whoever installs it, `install/PANDUAN-PEMAKAI.md` for the person who uses it.

## Setup (development)

```bash
uv tool install paper-search-mcp --with "mcp<2" --force   # 0.1.4 does not run under mcp 2.x
uv sync
uv run atjournal-import-sjr "scimagojr 2025.csv"           # CSV downloaded by hand from scimagojr.com
uv run pytest
uv run python scripts/smoke.py                              # live check against the real APIs
```

Open Claude Code in this folder; `.mcp.json` registers both servers. Test prompts are in `docs/uji-prompt.md`, design in `docs/specs/`.

Optional environment variables are listed in `.env.example`.
