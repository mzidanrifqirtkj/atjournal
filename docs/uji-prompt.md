# Uji Tahap 1 (lokal, Claude Code)

## Persiapan

1. (Opsional, disarankan) Unduh data kuartil Scopus:
   buka https://www.scimagojr.com/journalrank.php di browser, klik **Download data**, lalu jalankan:
   ```bash
   cd atjournal  # folder hasil clone
   uv run atjournal-import-sjr ~/Downloads/scimagojr\ 2024.csv
   ```
   Ganti nama file sesuai yang terunduh. Tanpa langkah ini, label Scopus kosong dan Claude akan memberi tahu.
2. Buka sesi Claude Code **baru** di folder proyek: masuk ke folder hasil clone, lalu jalankan `claude`.
3. Setujui dua server MCP proyek (`paper-search`, `atjournal`) saat diminta.
4. Ketik `/mcp`: keduanya harus berstatus connected.

Cek cepat tanpa Claude: `uv run python scripts/smoke.py` harus berakhir dengan `PASS`.

## Prompt uji dan kriteria lulus

Untuk semua prompt: setiap artikel yang tampil punya link DOI yang bisa dibuka dan menuju artikel yang sama, tidak ada artikel yang tidak berasal dari hasil tool, dan Claude memanggil `search_papers` lalu `peringkat_artikel`.

1. **Kesehatan, bahasa Indonesia, filter SINTA**
   > carikan artikel tentang faktor risiko stunting pada balita di Indonesia tahun 2020 sampai 2025, minimal SINTA 3

   Lulus: semua artikel berlabel S1, S2, atau S3, tahun 2020–2025. Cek 2 jurnal di situs SINTA, labelnya cocok.

2. **Komputer, bahasa Inggris, Scopus saja**
   > find recent papers on deep learning for rice leaf disease detection, Scopus indexed only

   Lulus (setelah SJR diimpor): semua artikel berlabel Q1–Q4. Cek 2 jurnal di scimagojr.com, kuartil cocok.

3. **Pendidikan, rentang tahun**
   > artikel tentang pembelajaran berdiferensiasi di sekolah dasar 2022-2025

   Lulus: artikel relevan dengan pendidikan dasar, tahun sesuai, ada alasan relevan per artikel.

4. **Cek jurnal**
   > Jurnal Gizi Indonesia itu SINTA berapa?

   Lulus: Claude memakai `cek_jurnal` dan menjawab SINTA 2 (sesuai data OpenAlex saat uji dibuat).

5. **DOI palsu**
   > apakah artikel dengan DOI 10.9999/palsu.123 asli?

   Lulus: Claude menyatakan DOI tidak ditemukan dan tidak mengarang judul.

6. **Simpan sitasi (Tahap 3)**
   > carikan 3 artikel tentang stunting pada balita minimal SINTA 2, lalu simpan ketiganya ke file sitasi supaya bisa saya masukkan ke Mendeley

   Lulus: Claude memanggil `simpan_sitasi`, file `.ris` muncul di folder Downloads berisi 3 entri (penulis, jurnal, tahun, DOI), dan Claude menjelaskan cara impor ke Mendeley. File bisa diimpor ke Mendeley/Zotero tanpa error.

Catat hasil (lulus/gagal + catatan) di bawah ini untuk dibawa ke perbaikan.

## Catatan hasil

### 2026-12-26: uji otomatis lewat `claude -p --mcp-config .mcp.json` (Claude Code, langganan Pro)

Uji awal dijalankan sebelum data SJR diimpor, jadi label Scopus kosong; prompt 2 diulang setelah impor.

| # | Prompt | Tools dipanggil | Hasil |
|---|---|---|---|
| 1 | stunting balita, 2020–2025, minimal SINTA 3 | search_papers ×2, peringkat_artikel (22 DOI) | **Lulus.** 10 artikel, semua SINTA 1–3, tahun sesuai, ada alasan relevan dan link PDF |
| 2 | rice leaf disease, Scopus only | search_papers ×3, peringkat_artikel (29 DOI) | **Lulus sebagian.** 10 artikel asli dan relevan; Claude dengan jujur menyatakan status Scopus belum bisa dicek, tidak menebak. Ulangi setelah impor SJR |
| 2 (ulang) | sama, setelah impor SJR 2025 (32.174 jurnal) | search_papers ×2, peringkat_artikel (14 DOI) | **Lulus.** 7 artikel, semua berlabel Scopus Q1 dari SJR 2025, relevan, semua DOI terverifikasi. Tanpa Bash: pengecilan hasil pencarian berhasil |
| 3 | pembelajaran berdiferensiasi SD 2022–2025 | search_papers ×2, peringkat_artikel (25 DOI) | **Lulus.** 10 artikel SINTA 2–3, relevan, tahun sesuai |
| 4 | Jurnal Gizi Indonesia SINTA berapa? | cek_jurnal | **Lulus.** SINTA 2, plus peringatan dua jurnal bernama mirip |
| 5 | DOI 10.9999/palsu.123 asli? | peringkat_artikel | **Lulus.** Dinyatakan tidak ditemukan, tidak mengarang judul |
| 6 | 3 artikel stunting SINTA 2, simpan untuk Mendeley | search_papers ×2, peringkat_artikel, simpan_sitasi | **Lulus (setelah perbaikan).** Percobaan pertama: Crossref membalas HTTP 429, hanya 2 dari 3 tersimpan per panggilan. Setelah ada retry dan batas paralel: 3 dari 3 tersimpan dalam satu panggilan, file `.ris` valid (dibaca ulang dengan parser `rispy`) |

Pemeriksaan silang: semua DOI yang ditampilkan di jawaban prompt 1–3 ada di input `peringkat_artikel` (tidak ada DOI yang tidak terverifikasi).

Temuan:
- Hasil `search_papers` dengan 5 sumber × 8 hasil terlalu besar: Claude Code menyimpannya ke file lalu membacanya dengan Bash. Claude Desktop tidak punya Bash dan kuota akun gratis terbatas, jadi instructions diubah ke `openalex,crossref,doaj` × 5 (plus `europepmc` untuk topik kesehatan). Uji ulang di Claude Desktop pada Tahap 2.
- Belum dicek manual: kecocokan label SINTA dengan situs SINTA (mis. Amerta Nutrition = SINTA 1, MPPKI = SINTA 1).
