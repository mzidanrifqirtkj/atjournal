# Panduan pemasangan atjournal di laptop Windows

Panduan ini untuk orang yang memasang (pemilik), bukan untuk pemakai. Cukup dikerjakan sekali per laptop, sekitar 10–15 menit, dan butuh internet.

Setelah terpasang, pemakai cukup membuka Claude Desktop dan mengetik permintaan seperti "carikan artikel stunting balita, minimal SINTA 3". Claude mencari artikel lewat paper-search-mcp, memeriksa keasliannya dan memberi label SINTA/Scopus lewat atjournal, lalu bisa menyimpan sitasi untuk Mendeley atau Zotero.

## Yang perlu disiapkan

- Laptop Windows 10 atau 11 dengan internet.
- Akun Claude milik pemakai. Paket gratis bisa dicoba, tetapi batas pesannya kecil. Satu pencarian memakai beberapa panggilan alat, jadi batas itu cepat habis. Kalau sering dipakai, Pro lebih nyaman.
- Folder atjournal (lihat langkah 2).
- File data Scopus dari SCImago, misalnya `scimagojr 2025.csv` (lihat langkah 3).

## Langkah 1: pasang Claude Desktop

1. Buka https://claude.ai/download lalu unduh versi Windows. Pakai installer dari situs ini, bukan dari Microsoft Store, karena versi Store menyimpan pengaturannya di folder lain. Script tetap menangani keduanya, tetapi versi situs lebih jarang bermasalah.
2. Pasang, buka, lalu login dengan akun Claude pemakai.
3. Tutup Claude Desktop sepenuhnya: klik kanan ikon Claude di pojok kanan bawah layar (dekat jam), lalu pilih **Quit**. Menutup jendela saja tidak cukup.

## Langkah 2: salin folder atjournal ke laptop

Pilih salah satu cara:

- **Dari GitHub.** Login ke github.com dengan akun pemilik repo, buka repo `atjournal`, klik tombol hijau **Code**, lalu **Download ZIP**. Sebelum diekstrak, klik kanan file ZIP, pilih **Properties**, centang **Unblock** bila ada, lalu klik OK. Setelah itu ekstrak, misalnya ke `C:\atjournal`.
- **Dari flashdisk.** Salin folder proyek tanpa subfolder `.venv`.

Biarkan folder ini tetap ada setelah pemasangan. Folder ini dipakai lagi saat memperbarui atjournal.

## Langkah 3: siapkan data Scopus

Label Scopus (Q1–Q4) diambil dari file CSV SCImago. File ini tidak ikut di GitHub dan situsnya menolak unduhan otomatis, jadi harus diunduh lewat browser:

1. Buka https://www.scimagojr.com/journalrank.php.
2. Klik **Download data**. File yang terunduh bernama seperti `scimagojr 2025.csv`.
3. Pindahkan file itu ke folder atjournal (sejajar dengan `pyproject.toml` dan folder `install`).

Kalau file sudah ada di komputer lain, salin saja. Tanpa file ini atjournal tetap berjalan, tetapi label Scopus tidak muncul (label SINTA tetap muncul).

## Langkah 4: jalankan pemasang

1. Buka folder `install` di dalam folder atjournal.
2. Klik dua kali **pasang.bat**.
   - Kalau muncul "Windows protected your PC", klik **More info** lalu **Run anyway**.
3. Ikuti jendela hitam yang muncul. Pemasang akan:
   1. memasang `uv` (pemasang Python) bila belum ada;
   2. memasang paper-search-mcp dan atjournal;
   3. mengimpor data Scopus dari file CSV;
   4. memeriksa apakah Claude Desktop masih terbuka. Bila masih terbuka, tutup lewat **Quit** lalu tekan Enter, atau ketik `T` lalu Enter supaya pemasang yang menutupnya;
   5. menanyakan email (opsional: tekan Enter untuk tanpa email). Email dipakai sebagai kontak saat meminta data ke OpenAlex, Crossref, dan Unpaywall, sehingga permintaan lebih jarang ditolak. Email ini tidak dikirim ke tempat lain. Saat pemasang dijalankan ulang, email ditanyakan lagi; kalau dikosongkan, email lama dihapus;
   6. mendaftarkan kedua server di pengaturan Claude Desktop. Pengaturan lain tetap utuh, dan file lama dicadangkan dengan nama `claude_desktop_config.json.backup-TANGGAL`.
4. Tunggu sampai muncul tulisan hijau **SELESAI**, lalu tekan tombol apa saja untuk menutup jendela.

Kalau muncul tulisan merah **GAGAL**, foto layarnya dan kirim ke pembuat atjournal. Pemasang aman dijalankan ulang.

Pilihan tambahan bisa diberikan lewat Command Prompt dari folder `install`:

```
pasang.bat -Email nama@contoh.com -OpenAlexKey KUNCI -SemanticScholarKey KUNCI -DoajKey KUNCI
```

Semua kunci opsional dan gratis. Dengan kunci, kuota pencarian milik sendiri (tanpa kunci, kuota dibagi dengan semua orang di jaringan internet yang sama), sehingga pencarian lebih cepat dan lebih jarang ditolak:

- `-OpenAlexKey`: buat di https://openalex.org/settings/api.
- `-SemanticScholarKey`: minta di https://www.semanticscholar.org/product/api. Hanya berguna bila Claude diminta mencari di Semantic Scholar; pencarian biasa tidak memakainya.
- `-DoajKey`: buat di https://doaj.org/apply-for-api-key/. Tanpa kunci, DOAJ dibatasi 100 permintaan per jam.

Kunci yang sudah dipasang tetap tersimpan saat `pasang.bat` dijalankan ulang tanpa parameternya.

Kalau muncul tulisan kuning **PERINGATAN** di langkah terakhir, ada satu salinan file pengaturan yang tidak bisa diubah (biasanya sisa Claude Desktop versi Microsoft Store), tetapi salinan lainnya sudah diperbarui. Selama tulisan akhirnya **SELESAI**, lanjutkan ke langkah 5. Kalau server tidak muncul di langkah 5, kirim pesan peringatan itu ke pembuat atjournal.

## Langkah 5: periksa di Claude Desktop

1. Buka Claude Desktop.
2. Buka **Settings**, lalu **Developer**. Harus ada `paper-search` dan `atjournal` dengan status running. Di beberapa versi, menu ini ada di **Settings > Desktop app**.
3. Mulai percakapan baru dan ketik:

   ```
   carikan 5 artikel tentang stunting balita, minimal SINTA 3
   ```

4. Saat Claude meminta izin memakai alat, pilih izinkan selalu (**Always allow**) supaya pemakai tidak ditanya terus.
5. Hasil yang benar: daftar artikel dengan label seperti "SINTA 2" atau "Scopus Q1", link DOI, dan alasan relevan.
6. Uji juga menyimpan sitasi: `simpan nomor 1 dan 2 untuk Mendeley`. File `.ris` harus muncul di folder Downloads.
7. Kalau Mendeley atau Zotero sudah terpasang, impor file `.ris` tadi (langkahnya ada di `PANDUAN-PEMAKAI.md`) dan periksa penulis, judul, dan tahunnya.

Kirim hasil langkah 5 ke pembuat atjournal, terutama bila ada langkah yang gagal. Pemasangan di Windows belum pernah diuji di laptop sungguhan.

## Kalau ada masalah

| Gejala | Yang dicoba |
| --- | --- |
| `paper-search`/`atjournal` tidak muncul di Settings > Developer | Tutup Claude Desktop lewat **Quit**, buka lagi. Kalau masih tidak muncul, jalankan `pasang.bat` sekali lagi. |
| Status server failed | Buka log `%APPDATA%\Claude\logs\mcp-server-atjournal.log` (atau `mcp-server-paper-search.log`). Kalau tidak ada, cek `%LOCALAPPDATA%\Claude\logs`. Kirim isinya ke pembuat atjournal. |
| Server hilang setelah Claude Desktop diperbarui | Beberapa versi Claude Desktop menimpa file pengaturannya. Jalankan `pasang.bat` lagi. |
| Claude tidak memakai alat dan menjawab dari ingatannya | Minta ulang dengan menyebut "pakai atjournal". Kalau terus terjadi, cek bahwa kedua server running. |
| Label Scopus tidak pernah muncul | Data SCImago belum diimpor. Ulangi langkah 3 dan 4. |
| Antivirus memblokir `uv.exe` atau program di `%USERPROFILE%\.local\bin` | Izinkan folder itu di antivirus, lalu jalankan `pasang.bat` lagi. |

Letak file yang dibuat pemasang:

- Program: `%USERPROFILE%\.local\bin` (`uv.exe`, `paper-search-mcp.exe`, `atjournal-mcp.exe`, dan lainnya).
- Data atjournal (cache dan data Scopus): `%LOCALAPPDATA%\atjournal`.
- Pengaturan Claude Desktop: `%APPDATA%\Claude\claude_desktop_config.json`. Versi Microsoft Store juga memakai `%LOCALAPPDATA%\Packages\Claude_...\LocalCache\Roaming\Claude\claude_desktop_config.json`; pemasang memperbarui keduanya.

## Memperbarui atjournal

Unduh ZIP terbaru seperti di langkah 2, ekstrak ke folder yang sama (timpa) atau ke folder baru, lalu jalankan `pasang.bat` lagi. Data Scopus yang sudah diimpor tetap tersimpan. Untuk memperbarui data Scopus tiap tahun, taruh CSV terbaru di folder atjournal sebelum menjalankan `pasang.bat`.

## Menghapus atjournal

1. Buka Command Prompt dan jalankan:

   ```
   %USERPROFILE%\.local\bin\uv.exe tool uninstall atjournal paper-search-mcp
   ```

2. Di Claude Desktop buka **Settings > Developer > Edit Config**, hapus bagian `"paper-search"` dan `"atjournal"` di dalam `"mcpServers"`, simpan, lalu tutup dan buka ulang Claude Desktop.
3. Hapus folder `%LOCALAPPDATA%\atjournal`.

## Catatan akurasi

- Label SINTA berasal dari data OpenAlex dan bisa tertinggal dari status terbaru. Untuk keperluan penting, cek langsung di https://sinta.kemdiktisaintek.go.id.
- Label Scopus berasal dari file SCImago yang diimpor. Tahun datanya ikut ditampilkan.
- Artikel yang DOI-nya tidak terdaftar dibuang otomatis. Artikel tanpa DOI hanya ditampilkan dengan tanda "belum terverifikasi".
