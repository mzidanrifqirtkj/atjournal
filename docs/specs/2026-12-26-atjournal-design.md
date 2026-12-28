# atjournal — paper-search-mcp + tool peringkat jurnal (SINTA/Scopus) di Claude Desktop Windows

## Context

Pengguna ingin artikel jurnal nasional dan internasional yang cocok dengan kebutuhan, akurat (tidak dikarang), cukup lewat chat. Pemakai akhirnya **orang lain yang awam teknologi, memakai laptop Windows**. Pemilik hanya punya Claude Pro dan tidak mau membayar Claude API.

Pengguna sudah memasang **paper-search-mcp** (CLI `paper-search`, server `paper-search-mcp`, transport stdio saja). Alat ini sudah mencari ke lebih dari 20 sumber (OpenAlex, Crossref, DOAJ, PubMed, Europe PMC, arXiv, Semantic Scholar, CORE, dll.). Uji coba "stunting balita Indonesia" menghasilkan artikel jurnal Indonesia ber-DOI. Yang **belum ada: label SINTA (S1–S6) dan kuartil Scopus/SJR (Q1–Q4), dan ini wajib**.

Solusi: di laptop Windows pemakai, pasang **Claude Desktop** (akun Claude miliknya sendiri, boleh gratis) dengan dua server MCP lokal:
1. `paper-search-mcp` (sudah ada, tidak diubah) untuk mencari artikel.
2. `atjournal` (yang kita bangun, kecil) untuk memverifikasi DOI dan memberi label SINTA/SJR.

Tanpa VPS, tanpa biaya API, tanpa 9router. Pencarian lewat HP/claude.ai web tidak dicakup (butuh server HTTPS, ditunda).

## Cara kerja (yang dialami pemakai)

1. Pemakai membuka Claude Desktop dan mengetik: "carikan artikel stunting balita di Jawa Tengah 2021–2025, minimal SINTA 3".
2. Claude memanggil `paper-search-mcp` dengan kata kunci Indonesia dan Inggris.
3. Claude memanggil `atjournal.peringkat_artikel` dengan daftar DOI hasil pencarian.
4. Claude menyaring sesuai filter, lalu menampilkan 10 artikel terbaik dengan label SINTA/Scopus, link DOI, dan alasan relevan.

Instruksi alur kerja ini ditaruh di field `instructions` server MCP `atjournal`, sehingga Claude otomatis tahu langkahnya tanpa pemakai mengatur apa pun.

## Server MCP `atjournal` (Python, stdio)

Tools:
- `peringkat_artikel(dois: list[str])` — untuk tiap DOI: ambil metadata dari OpenAlex (fallback Crossref). DOI yang tidak ditemukan ditandai "TIDAK TERVERIFIKASI" (ini sekaligus langkah verifikasi). Dari metadata diambil judul jurnal dan ISSN, lalu dicari label SINTA dan kuartil SJR. Keluaran ringkas per DOI: verified, jurnal, ISSN, sinta, sjr_quartile, sjr_tahun, is_oa, url.
- `cek_jurnal(nama_atau_issn: str)` — label SINTA/SJR satu jurnal (untuk pertanyaan "jurnal X itu SINTA berapa?").
- `instructions`: alur kerja di atas; Claude wajib hanya menyebut artikel dari hasil tool, wajib menampilkan DOI/link dan label, membuang artikel tidak terverifikasi, memakai bahasa Indonesia sederhana, serta memperluas atau menerjemahkan kata kunci bila hasil sedikit.

File (proyek di /home/zee/me/projects/atjournal):
- `pyproject.toml` — paket `atjournal` dengan entry point `atjournal-mcp`; deps: mcp (SDK resmi; API dicek via Context7 saat implementasi), httpx, selectolax; dev: pytest, pytest-asyncio, respx.
- `src/atjournal/server.py` — definisi server, tools, instructions.
- `src/atjournal/metadata.py` — lookup DOI ke OpenAlex/Crossref, ambil ISSN (print + electronic).
- `src/atjournal/sjr.py` — saat pertama jalan, unduh CSV peringkat jurnal SCImago, simpan ke SQLite, refresh bila lebih dari 1 tahun; lookup kuartil per ISSN.
- `src/atjournal/sinta.py` — lookup SINTA per ISSN atau nama dengan scraping halaman pencarian jurnal SINTA, cache SQLite 30 hari, jeda sopan antar request. URL dan struktur halaman diverifikasi saat implementasi.
- `src/atjournal/cache.py` — SQLite stdlib di folder data pengguna (`%LOCALAPPDATA%\atjournal` di Windows, `~/.local/share/atjournal` di Linux).
- `src/atjournal/config.py` — `CONTACT_EMAIL` opsional dari env (polite pool OpenAlex/Crossref), tidak di-hardcode.
- `tests/` — fixture respons rekaman OpenAlex/Crossref, potongan CSV SCImago, contoh HTML SINTA; tanpa panggilan live.

## Instalasi di Windows (dikerjakan pemilik sekali)

- `install/install-windows.ps1`:
  1. pasang `uv` (installer resmi PowerShell) bila belum ada;
  2. `uv tool install paper-search-mcp`;
  3. `uv tool install` paket atjournal (dari folder/zip proyek atau URL git);
  4. buat `.env` paper-search (mis. `UNPAYWALL_EMAIL`);
  5. gabungkan dua entri `mcpServers` ke `%APPDATA%\Claude\claude_desktop_config.json` tanpa menghapus entri lain (backup dulu);
  6. pesan "Tutup lalu buka ulang Claude Desktop".
- `install/PANDUAN-PEMASANGAN.md` — untuk pemilik: unduh Claude Desktop, login akun pemakai, jalankan script, cek ikon tools muncul.
- `install/PANDUAN-PEMAKAI.md` — untuk orang awam: cara bertanya, contoh kalimat, arti label SINTA/Q, cara membuka artikel.
- Format config dan lokasi file Claude Desktop dicek di dokumentasi resmi saat implementasi. Paket satu-klik `.mcpb` dipertimbangkan bila mudah untuk Python; bila tidak, cukup script.

## Tahap 1: uji lokal di mesin ini (Linux, Claude Code + Claude Pro) — dikerjakan dulu

Claude Code yang sudah login dengan Claude Pro berperan sebagai "Claude Desktop": memakai dua server MCP yang sama dengan instructions yang sama, sehingga alurnya identik dengan nanti di Windows. Tidak perlu API key berbayar. 9router tidak diperlukan untuk pengujian; bila Claude Code-mu sudah dirutekan lewat 9router, pengujian tetap jalan, dan pengaturannya tidak diubah oleh proyek ini.

File tambahan:
- `.mcp.json` (scope proyek Claude Code): `paper-search` → `paper-search-mcp` (sudah terpasang di `~/.local/bin`); `atjournal` → `uv run --directory /home/zee/me/projects/atjournal atjournal-mcp`. Format dicek di dokumentasi Claude Code saat implementasi.
- `.env.example` → disalin jadi `.env` (git-ignored): `CONTACT_EMAIL`, dan untuk paper-search `UNPAYWALL_EMAIL`, `DOAJ_API_KEY` opsional (dimasukkan lewat field `env` di `.mcp.json` atau file `~/.config/paper-search-mcp/.env`).
- `scripts/smoke.py` — panggil fungsi tool `atjournal` langsung tanpa Claude (beberapa DOI asli dari hasil uji stunting + satu DOI palsu), cetak label SINTA/SJR. Untuk uji cepat setelah perubahan kode.
- `docs/uji-prompt.md` — daftar 5 permintaan uji (bahasa Indonesia/Inggris, filter SINTA, Scopus saja, rentang tahun, pertanyaan "jurnal X SINTA berapa?") beserta kriteria lulus.

Cara uji: buka sesi Claude Code baru di folder proyek, setujui dua server MCP, cek `/mcp` menampilkan keduanya terhubung, lalu jalankan prompt dari `docs/uji-prompt.md`.

## Tahap 2: deploy ke laptop Windows (setelah Tahap 1 lulus)

Script install Windows + dua panduan seperti di bagian "Instalasi di Windows".

## Urutan implementasi

1. `git init`, `.gitignore`, simpan spec ini ke `docs/specs/2026-12-26-atjournal-design.md`.
2. Scaffold paket `uv` + cache + config.
3. metadata.py (TDD).
4. sjr.py (TDD).
5. sinta.py (TDD, cek situs nyata sekali untuk struktur).
6. server.py + instructions.
7. `.mcp.json`, `.env.example`, `scripts/smoke.py`, `docs/uji-prompt.md`, lalu jalankan uji Tahap 1.
8. (Tahap 2) Script install Windows + dua panduan.

## Verifikasi

- `uv run pytest` lolos.
- Di Linux (mesin dev): `claude mcp add atjournal -- uv run atjournal-mcp` plus paper-search-mcp, lalu uji 3 permintaan nyata (kesehatan ID + minimal SINTA 3; komputer EN + Scopus saja; pendidikan 2022–2025). Cek manual beberapa DOI terbuka ke artikel yang benar, dan label cocok dengan situs SINTA/SCImago.
- DOI palsu (mis. `10.9999/palsu.123`) harus ditandai tidak terverifikasi.
- Windows: tidak bisa diuji dari mesin ini. Pemilik menjalankan script di laptop Windows, membuka Claude Desktop, dan melakukan satu pencarian; error yang muncul dibawa kembali untuk diperbaiki.

## Google Scholar

paper-search-mcp sudah punya sumber `google_scholar` (scraping, tanpa API resmi). Uji dari mesin dev mengembalikan 0 hasil, kemungkinan diblokir CAPTCHA. Sumber ini dibiarkan aktif sebagai bonus (sudah termasuk `-s all`), tapi alur kerja tidak bergantung padanya. Instructions `atjournal` memberi tahu Claude: bila Google Scholar kosong atau error, lanjutkan dengan sumber lain tanpa mengulang. Hasil Google Scholar tanpa DOI tidak bisa diverifikasi lewat `peringkat_artikel`, jadi ditampilkan dengan label "belum terverifikasi" atau dibuang. Opsi proxy (`GOOGLE_SCHOLAR_PROXY_URL`) atau layanan berbayar seperti SerpApi tidak dipakai sekarang.

## Tahap 3 (opsional, setelah Tahap 2): export file sitasi .ris

Diputuskan 2026-12-26, menggantikan rencana integrasi langsung ke Zotero: satu format file yang bisa diimpor ke Mendeley, Zotero, maupun EndNote, tanpa bergantung pada server MCP pihak ketiga atau API Mendeley (OAuth).

- Tool baru `simpan_sitasi(dois: list[str], nama_file?: str)` di atjournal: ambil metadata lengkap dari Crossref/OpenAlex (penulis, judul, jurnal, tahun, volume, nomor, halaman, ISSN, DOI, URL), tulis file `.ris` ke folder Downloads pemakai (`%USERPROFILE%\Downloads` di Windows), kembalikan path file dan jumlah artikel.
- Hanya DOI yang terverifikasi yang ditulis; DOI gagal dilaporkan.
- Instructions: bila pemakai minta "simpan", "export", "masukkan ke Mendeley/Zotero", panggil tool ini lalu jelaskan cara impor (Mendeley: Add new, Import library, pilih file .ris. Zotero: File, Import).
- `install/PANDUAN-PEMAKAI.md` ditambah langkah impor untuk Mendeley dan Zotero, serta cara memakai Mendeley Cite / plugin Zotero di Word.

## Dievaluasi, tidak dipakai

- Integrasi langsung Zotero via MCP komunitas: diganti export .ris (lihat Tahap 3).
- paper-qa (FutureHouse): tanya-jawab atas PDF milik sendiri, bukan mesin pencari; wajib API LLM + embedding (default OpenAI) atau model lokal yang terlalu berat. Kebutuhan merangkum PDF sudah ditangani Claude Desktop.
- scholarly: scraping Google Scholar; README-nya sendiri memperingatkan pemblokiran IP dan menyarankan proxy. Sumber `google_scholar` di paper-search-mcp sudah setara.

## Ditunda / tidak dipakai

- Server HTTPS di VPS (connector claude.ai dan web form tanpa AI): hanya bila nanti perlu akses dari HP.
- Garuda: banyak jurnalnya sudah terjaring lewat OpenAlex/Crossref; ditambah nanti bila terasa kurang.
- 9router dan Claude API berbayar: tidak diperlukan.

## Perubahan saat implementasi (2026-12-26)

- **SINTA dari OpenAlex, bukan scraping.** Situs SINTA menolak akses otomatis (HTTP 403). OpenAlex menyimpan label SINTA di field `listed_in` sumber jurnal (mis. `sinta-s2`), jadi `sinta.py` tidak dibuat. `sinta=null` berarti tidak tercatat di OpenAlex, bukan pasti tidak terakreditasi.
- **SJR diimpor manual.** scimagojr.com memblokir unduhan otomatis (Cloudflare). CSV diunduh lewat browser lalu diimpor dengan `atjournal-import-sjr <file>`.
- **mcp SDK 2.x** (`MCPServer`) dipakai untuk atjournal.
- **paper-search-mcp 0.1.4 rusak dengan mcp 2.x** (memakai `mcp.server.fastmcp`). Harus dipasang dengan `uv tool install paper-search-mcp --with "mcp<2" --force`. Script install Windows wajib memakai pin ini.
- **OpenAlex API key** opsional (`OPENALEX_API_KEY`). Tanpa kunci, kuota harian gratis dibagi per alamat IP.

## Perubahan saat implementasi Tahap 2 (2026-12-27)

- **Pengaturan Claude Desktop ditulis oleh Python, bukan PowerShell.** `atjournal-setup-desktop` (`src/atjournal/desktop.py`) menggabungkan entri `mcpServers` ke `claude_desktop_config.json`: entri dan pengaturan lain tetap utuh, file lama dicadangkan (`.backup-YYYYmmdd-HHMMSS`), file yang bukan JSON valid tidak disentuh, dan hasilnya UTF-8 tanpa BOM. Logika ini bisa diuji dengan pytest di Linux, sedangkan `ConvertTo-Json`/`Set-Content` di Windows PowerShell 5.1 menulis BOM. `install-windows.ps1` cukup memasang uv dan kedua tool, mengimpor SJR, lalu memanggil perintah ini.
- **Path program absolut dan environment eksplisit.** Claude Desktop menjalankan server dengan environment terbatas, jadi entri berisi path `.exe` dari `uv tool dir --bin` serta `ATJOURNAL_DATA_DIR`, `ATJOURNAL_EXPORT_DIR` (folder Downloads dari Windows, termasuk bila dipindah ke OneDrive), dan `PYTHONUTF8=1`. Variabel yang ditambahkan manual ke entri kita (mis. `OPENALEX_API_KEY`) tetap dipertahankan saat pemasang dijalankan ulang.
- **Versi Microsoft Store (MSIX).** Claude Desktop versi Store membaca salinan AppData di `%LOCALAPPDATA%\Packages\Claude_*\LocalCache\Roaming\Claude\`. Pemasang memperbarui file di sana dan di `%APPDATA%\Claude\`. Panduan menyarankan installer dari claude.ai/download.
- **Tool `panduan_cari_artikel`.** Ada laporan bahwa Claude Desktop tidak meneruskan `instructions` server MCP ke model. Alur kerja yang sama kini juga disajikan lewat tool dengan deskripsi "wajib dipanggil sekali di awal", dan deskripsi `peringkat_artikel` merujuk ke tool itu. Uji tanpa instructions (Claude Code dengan instructions dikosongkan): Claude memanggil `panduan_cari_artikel` lebih dulu lalu mengikuti alurnya; 5 artikel SINTA 1–3, semua DOI melewati `peringkat_artikel`.
- **Versi dipatok.** paper-search-mcp `==0.1.4` dengan `mcp<2`, Python 3.12 (diunduh uv bila belum ada). atjournal dipasang dari folder proyek dengan `uv tool install --force --reinstall`, jadi repo tidak perlu publik.
- **Impor SJR dijaga.** CSV yang tidak berisi jurnal ber-ISSN tidak lagi menghapus data lama, dan `atjournal-import-sjr` mencetak pesan GAGAL yang jelas, bukan traceback.
- **Paket `.mcpb` tidak dipakai.** paper-search-mcp juga perlu dipasang, jadi satu script tetap lebih sederhana daripada dua paket ekstensi.
- **Belum diuji di Windows.** Script diuji sintaksnya dengan PowerShell 7 dan dijalankan penuh di Linux dengan folder terisolasi. Bagian khusus Windows (Shell.Application untuk folder Downloads, deteksi proses Claude Desktop, path MSIX, Windows PowerShell 5.1) belum dicoba di laptop sungguhan.

## Tambahan pencarian (2026-12-28)

- **`cari_garuda`.** Garuda (`garuda.kemdiktisaintek.go.id`; domain lama `garuda.kemdikbud.go.id` sudah tidak aktif) tidak punya API, jadi halaman pencariannya di-parse dengan selectolax (backend lexbor; backend modest sudah dihapus di selectolax 1.0). Pencarian berdasarkan judul, 10 hasil per halaman, cache 1 hari. Uji langsung "literasi digital siswa": 10 hasil, beberapa DOI-nya tidak terdaftar di Crossref maupun doi.org. Artikel seperti itu memang ada di Garuda, jadi boleh ditampilkan sebagai "belum terverifikasi" dengan link Garuda, bukan dibuang sebagai palsu.
- **`artikel_terkait`.** paper-search-mcp 0.1.4 (versi terbaru di PyPI) tidak punya alat sitasi, jadi dibuat di atjournal dengan filter OpenAlex `cites:` dan `cited_by:`, diurutkan berdasarkan jumlah sitasi, lalu dilewatkan ke `rank_articles`. Cache 30 hari.
- **Google Scholar tetap tidak dipakai.** Dicek ulang: `scholar.google.com` langsung mengarahkan ke halaman CAPTCHA `google.com/sorry`, dan `search_google_scholar` mengembalikan 0 hasil. Satu-satunya jalan yang andal adalah layanan berbayar (mis. SerpApi) atau proxy, yang melanggar syarat tanpa biaya.
- **Kunci API paper-search.** Pemasang menerima `-SemanticScholarKey` dan `-DoajKey`.
- **Uji headless.** Permintaan "5 artikel literasi digital siswa SMA minimal SINTA 3, lalu 3 artikel yang mengutip nomor 1": Claude memanggil `cari_garuda` dua kali dan `artikel_terkait` sekali. Semua 8 DOI yang ditampilkan berasal dari hasil tool, dan semuanya SINTA 2–3.
