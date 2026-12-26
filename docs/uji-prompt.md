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

Catat hasil (lulus/gagal + catatan) di bawah ini untuk dibawa ke perbaikan.

## Catatan hasil

-
