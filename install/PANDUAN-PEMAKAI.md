# Panduan mencari artikel jurnal dengan Claude

Claude di laptop ini sudah dibekali dua alat:

- **paper-search**: mencari artikel di banyak sumber jurnal nasional dan internasional.
- **atjournal**: mencari juga di Garuda (indeks jurnal nasional), memeriksa bahwa artikelnya benar-benar ada, memberi label peringkat jurnal (SINTA dan Scopus), dan mencari artikel yang saling mengutip.

Kamu cukup mengetik permintaan biasa. Tidak perlu tahu cara kerja alatnya.

## Cara bertanya

Buka **Claude** dari menu Start, klik percakapan baru, lalu ketik apa yang kamu cari. Makin jelas permintaanmu, makin cocok hasilnya. Sebutkan bila perlu:

- **topik**, misalnya "stunting balita di Jawa Tengah";
- **tahun**, misalnya "2021 sampai 2025";
- **peringkat**, misalnya "minimal SINTA 3", "hanya Scopus", atau "Scopus Q1 atau Q2";
- **jumlah**, misalnya "10 artikel".

Contoh kalimat:

```
carikan 10 artikel tentang stunting balita di Jawa Tengah tahun 2021-2025, minimal SINTA 3
```

```
saya butuh referensi internasional Scopus Q1 tentang machine learning untuk deteksi penyakit tanaman
```

```
artikel tentang motivasi belajar siswa SD setelah pandemi, bahasa Indonesia saja
```

```
jurnal "Gizi Indonesia" itu SINTA berapa?
```

```
ringkas artikel nomor 2 dalam 5 poin
```

```
carikan artikel lain yang mengutip artikel nomor 1
```

```
apa saja sumber rujukan artikel nomor 3?
```

Pertama kali Claude memakai alat, akan muncul permintaan izin. Pilih izinkan selalu (**Always allow**).

Pencarian butuh waktu sekitar setengah sampai dua menit karena Claude mencari di beberapa sumber lalu memeriksa setiap artikel. Tunggu sampai jawabannya selesai.

## Membaca hasilnya

Setiap artikel ditampilkan dengan judul, tahun, nama jurnal, label peringkat, link, dan alasan kenapa artikel itu cocok.

**Label SINTA** (jurnal terakreditasi di Indonesia):

- **SINTA 1** paling tinggi, **SINTA 6** paling rendah.
- "Minimal SINTA 3" berarti SINTA 1, 2, atau 3.
- Tidak ada label SINTA belum tentu tidak terakreditasi. Bisa jadi datanya belum tercatat.

**Label Scopus** (jurnal internasional bereputasi):

- **Q1** paling tinggi, lalu **Q2**, **Q3**, dan **Q4**.
- Tahun data Scopus ikut disebut, misalnya data 2025.

**Tanda lain:**

- **belum terverifikasi**: artikel tidak punya DOI, jadi keasliannya belum bisa diperiksa. Buka linknya dan periksa sendiri sebelum dipakai.
- **jurnal dicurigai dibajak**: ada situs palsu yang meniru jurnal ini. Hindari, atau pastikan alamat situsnya benar.

Artikel yang DOI-nya palsu atau tidak terdaftar sudah dibuang otomatis dan tidak akan ditampilkan.

## Membuka artikel

- **Link DOI** membuka halaman resmi artikel di situs jurnal.
- **Link PDF** (bila ada) langsung membuka file artikel lengkap yang gratis.
- Kalau tidak ada PDF gratis, artikel mungkin berbayar. Coba cari judulnya di Google Scholar, atau minta lewat perpustakaan kampus.

## Menyimpan sitasi ke Mendeley atau Zotero

Setelah daftar artikel muncul, ketik misalnya:

```
simpan nomor 1, 3, dan 5 untuk Mendeley
```

Claude membuat file berakhiran `.ris` di folder **Downloads** dan memberi tahu nama filenya. File ini berisi data lengkap artikel (penulis, judul, jurnal, tahun, halaman, DOI) yang bisa dibaca Mendeley, Zotero, dan EndNote.

**Mendeley Reference Manager:**

1. Buka Mendeley Reference Manager.
2. Klik **+ Add new**, pilih **Import library**, lalu pilih **RIS**.
3. Pilih file `.ris` dari folder Downloads.

Cara lain: seret file `.ris` ke jendela Mendeley.

**Zotero:**

1. Buka Zotero.
2. Klik menu **File**, lalu **Import...**.
3. Pilih **A file**, lalu pilih file `.ris` dari folder Downloads.

File PDF tidak ikut tersimpan. Kalau perlu, unduh PDF-nya dari link di Claude lalu tambahkan sendiri di Mendeley atau Zotero.

## Memakai sitasi di Word

**Dengan Mendeley:**

1. Pasang Mendeley Cite: di Mendeley Reference Manager klik **Tools**, lalu **Install Mendeley Cite for Microsoft Word**. Cara lain: di Word klik **Insert**, **Get Add-ins**, cari "Mendeley Cite", lalu **Add**.
2. Di Word buka tab **References**, lalu **Mendeley Cite**.
3. Taruh kursor di tempat kutipan, cari artikelnya, lalu klik **Insert Citation**.
4. Untuk daftar pustaka, pilih **Insert Bibliography** di Mendeley Cite.

**Dengan Zotero:**

1. Saat Zotero dipasang, tab **Zotero** otomatis muncul di Word. Kalau belum ada, tutup lalu buka ulang Word.
2. Taruh kursor di tempat kutipan, klik **Add/Edit Citation**, ketik judul atau nama penulis, lalu tekan Enter.
3. Untuk daftar pustaka, klik **Add/Edit Bibliography**.

Gaya sitasi (APA, IEEE, dan lainnya) bisa dipilih di Mendeley Cite atau Zotero.

## Tips

- Kalau hasilnya sedikit, coba kata kunci yang lebih umum, atau hapus syarat tahun dan peringkat.
- Sudah menemukan satu artikel yang sangat cocok? Minta "artikel yang mengutip nomor X". Hasilnya biasanya lebih nyambung daripada mencari dengan kata kunci baru.
- Google Scholar tidak bisa dipakai karena Google memblokir pencarian otomatis. Sebagai gantinya Claude mencari di OpenAlex, Crossref, DOAJ, dan Garuda, yang isinya sebagian besar sama.
- Kalau topiknya sangat lokal, minta "artikel bahasa Indonesia". Kalau butuh referensi internasional, minta "bahasa Inggris" atau "Scopus".
- Selalu buka link artikel dan baca abstraknya sebelum dipakai. Claude membantu mencari, tetapi kamu yang memutuskan artikel mana yang tepat.
- Label SINTA bisa tertinggal dari status terbaru. Untuk keperluan penting seperti skripsi atau pengajuan artikel, cek ulang di https://sinta.kemdiktisaintek.go.id.
- Kalau Claude bilang batas pesan habis, tunggu sampai waktu yang disebutkan Claude, lalu lanjutkan.
- Kalau Claude menjawab tanpa mencari (tidak ada link DOI), minta ulang: "carikan lewat atjournal".
