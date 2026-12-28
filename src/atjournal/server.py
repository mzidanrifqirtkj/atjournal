"""atjournal MCP server: verify article DOIs and label journals with SINTA and Scopus (SJR)."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Any

import httpx
from mcp.server.mcpserver import Context, MCPServer

from .cache import Store
from .config import load_settings
from .service import Ranker

INSTRUCTIONS = """\
Kamu membantu orang awam mencari artikel jurnal ilmiah yang ASLI dan RELEVAN.
Tools pencarian datang dari server paper-search (tool search_papers); tools
verifikasi dan peringkat datang dari server ini (atjournal). Panduan ini juga
bisa diambil lewat tool panduan_cari_artikel; bila kamu sudah membacanya di
sini, tool itu tidak perlu dipanggil.

Alur kerja setiap permintaan mencari artikel:
1. Pahami topik, rentang tahun, dan syarat peringkat (mis. "minimal SINTA 3",
   "Scopus saja", "Q1/Q2"). Bila tidak disebut, jangan tanya; langsung cari.
2. Panggil search_papers minimal dua kali: satu dengan kata kunci bahasa
   Indonesia, satu dengan padanan bahasa Inggris. Pakai
   sources="openalex,crossref,doaj" dan max_results_per_source=5 agar
   hasil tidak terlalu panjang. Untuk topik kesehatan/kedokteran tambahkan
   europepmc. Google Scholar sering diblokir; bila kosong atau error,
   lanjutkan tanpa mengulang.
   Panggil juga cari_garuda dengan kata kunci bahasa Indonesia (indeks
   nasional Garuda; banyak jurnal SINTA 3-6 hanya ada di sana). Kata kunci
   Garuda dicocokkan dengan judul, jadi pakai 2-4 kata inti.
3. Kumpulkan semua DOI dari hasil (termasuk Garuda), lalu panggil
   peringkat_artikel sekali (maksimal 50 DOI).
4. Buang artikel dengan verified=false. Artikel tanpa DOI atau verified=null
   hanya boleh ditampilkan dengan label "belum terverifikasi".
   Pengecualian: artikel dari cari_garuda yang DOI-nya verified=false
   terindeks di Garuda tetapi DOI-nya tidak terdaftar. Boleh ditampilkan
   dengan label "belum terverifikasi" dan link Garuda (url) saja; jangan
   sebut DOI-nya. Artikel Garuda tanpa DOI diperlakukan sama.
5. Terapkan filter tahun dan peringkat. SINTA: S1 tertinggi, S6 terendah;
   "minimal SINTA 3" berarti S1, S2, atau S3. Scopus: Q1 tertinggi.
   sinta=null berarti tidak tercatat di OpenAlex, bukan pasti tidak
   terakreditasi.
6. Bila hasil sedikit (<5), perluas atau ganti kata kunci (sinonim,
   istilah lebih umum) dan ulangi langkah 2–5 satu kali.
7. Tampilkan maksimal 10 artikel paling relevan, urut dari yang paling
   cocok. Untuk tiap artikel: judul, tahun, nama jurnal, label SINTA
   (mis. "SINTA 2") dan/atau Scopus (mis. "Scopus Q1"), link DOI, link PDF
   gratis bila ada, dan satu kalimat sederhana "kenapa relevan".
   Tampilkan juga peringatan bila ada (jurnal dicurigai dibajak).

Aturan wajib:
- JANGAN PERNAH menyebut artikel, DOI, atau label peringkat yang tidak
  berasal dari hasil tool. Jangan mengarang atau menebak.
- Pakai bahasa Indonesia yang sederhana, tanpa istilah teknis.
- Bila ada catatan (notes) dari tool, misalnya data Scopus belum diimpor,
  sampaikan singkat ke pengguna.
- Untuk pertanyaan "jurnal X itu SINTA/Scopus berapa?", pakai cek_jurnal.

Artikel terkait:
- Bila pengguna minta artikel yang mirip, lanjutan, atau "yang mengutip
  nomor X", panggil artikel_terkait dengan DOI artikel itu dan
  arah="mengutip" (artikel lebih baru yang mengutipnya). Untuk "sumber
  rujukan nomor X", pakai arah="referensi". Hasilnya sudah diverifikasi dan
  berlabel; tampilkan dengan format yang sama.

Menyimpan sitasi:
- Bila pengguna minta "simpan", "export", "unduh sitasi", atau "masukkan ke
  Mendeley/Zotero", panggil simpan_sitasi dengan DOI artikel yang dipilih
  (mis. "nomor 1, 3, 5" berarti DOI dari daftar yang terakhir kamu tampilkan).
- Sampaikan lokasi file, jumlah artikel yang tersimpan, artikel yang gagal,
  dan langkah impor dari how_to_import dengan bahasa sederhana.
"""


@asynccontextmanager
async def lifespan(_server: MCPServer):
    settings = load_settings()
    store = Store(settings.db_path)
    async with httpx.AsyncClient(
        timeout=settings.timeout,
        headers={"User-Agent": settings.user_agent},
        follow_redirects=True,
    ) as client:
        yield {"ranker": Ranker(settings, store, client)}


mcp = MCPServer("atjournal", instructions=INSTRUCTIONS, lifespan=lifespan)


def _ranker(ctx: Context) -> Ranker:
    return ctx.request_context.lifespan_context["ranker"]


@mcp.tool()
def panduan_cari_artikel() -> str:
    """WAJIB dipanggil sekali di awal percakapan, sebelum mencari artikel jurnal
    atau menjawab soal peringkat jurnal (SINTA/Scopus) untuk pengguna.
    Berisi alur kerja dan aturan wajib: cari dengan search_papers, verifikasi
    dengan peringkat_artikel, cara menampilkan hasil, dan cara menyimpan sitasi.
    Lewati bila panduan ini sudah ada di instruksi server atjournal.
    """
    return INSTRUCTIONS


@mcp.tool()
async def peringkat_artikel(dois: list[str], ctx: Context) -> dict[str, Any]:
    """Verifikasi daftar DOI dan beri label peringkat jurnalnya.

    Wajib dipakai untuk semua DOI hasil search_papers sebelum artikel
    ditampilkan ke pengguna; jangan tampilkan artikel yang verified=false.
    Bila belum membaca alur kerjanya, panggil panduan_cari_artikel dulu.

    Untuk tiap DOI: cek keaslian di OpenAlex/Crossref, lalu kembalikan judul,
    tahun, jurnal, ISSN, label SINTA (S1-S6), kuartil Scopus/SJR (Q1-Q4),
    status open access, link DOI, dan link PDF gratis bila ada.
    verified=false berarti DOI palsu atau tidak ada; verified=null berarti
    server data sedang tidak bisa dihubungi. Maksimal 50 DOI per panggilan.
    """
    return await _ranker(ctx).rank_articles(dois)


@mcp.tool()
async def cari_garuda(kata_kunci: str, ctx: Context, halaman: int = 1) -> dict[str, Any]:
    """Cari artikel di Garuda (indeks artikel nasional Indonesia, Kemdiktisaintek).

    Kata kunci dicocokkan dengan judul artikel; pakai 2-4 kata inti bahasa
    Indonesia. Mengembalikan 10 artikel per halaman: judul, penulis, jurnal,
    tahun, penerbit, DOI, link PDF, dan potongan abstrak. Hasil belum
    diverifikasi: DOI-nya wajib diperiksa dengan peringkat_artikel.
    """
    return await _ranker(ctx).search_garuda(kata_kunci, halaman)


@mcp.tool()
async def artikel_terkait(doi: str, ctx: Context, arah: str = "mengutip", jumlah: int = 10) -> dict[str, Any]:
    """Cari artikel yang terhubung lewat sitasi dengan satu artikel (data OpenAlex).

    arah="mengutip": artikel yang mengutip artikel ini (biasanya lebih baru).
    arah="referensi": artikel yang dikutip artikel ini (daftar pustakanya).
    Diurutkan dari yang paling banyak dikutip, maksimal 25. Hasilnya sudah
    diverifikasi dan berlabel SINTA/Scopus seperti peringkat_artikel.
    """
    return await _ranker(ctx).related_articles(doi, arah, jumlah)


@mcp.tool()
async def cek_jurnal(nama_atau_issn: str, ctx: Context) -> dict[str, Any]:
    """Cek peringkat satu jurnal (label SINTA dan kuartil Scopus/SJR) dari nama atau ISSN-nya."""
    return await _ranker(ctx).check_journal(nama_atau_issn)


@mcp.tool()
async def simpan_sitasi(dois: list[str], ctx: Context, nama_file: str | None = None) -> dict[str, Any]:
    """Simpan artikel sebagai file sitasi .ris di folder Downloads.

    File .ris bisa diimpor ke Mendeley, Zotero, atau EndNote untuk membuat
    sitasi dan daftar pustaka otomatis di Word. Berisi penulis, judul, jurnal,
    tahun, volume, nomor, halaman, ISSN, DOI, dan abstrak. DOI yang tidak
    terdaftar tidak dimasukkan. nama_file opsional (tanpa folder).
    Maksimal 50 DOI per panggilan.
    """
    return await _ranker(ctx).export_citations(dois, nama_file)


def main() -> None:
    logging.getLogger("httpx").setLevel(logging.WARNING)
    mcp.run()


if __name__ == "__main__":
    main()
