# konten.blog

Otomatisasi konten untuk gussur.com.

## Sinkronisasi Threads → Instagram + WordPress

Workflow `Sync Threads to WP and IG Carousel` (tiap jam) mengambil utas Threads terbaru, menerbitkannya
sebagai carousel/foto Instagram, dan menyimpan gabungan utasnya sebagai draf WordPress.
Gambar slide disimpan di folder `ig/` repo ini (5 utas terakhir) dan diambil Instagram dari
alamat raw GitHub, jadi tidak lagi bergantung pada ImgBB (secret `IMGBB_API_KEY` boleh dihapus).
Status per utas ada di `sync_state.json`: bila Instagram atau WordPress gagal, hanya bagian itu
yang dicoba lagi pada run berikutnya, paling banyak 3 kali.
Token Threads dan Instagram diperpanjang tiap Senin oleh `Refresh Threads & Instagram Tokens`
(butuh secret `GH_PAT`).

## Draf artikel otomatis

Workflow `Draf Artikel Otomatis` berjalan Senin & Kamis 07:13 WIB:

1. mengumpulkan calon ide dari utas Threads terpopuler dan saran pencarian Google;
2. menilai ide (cocok dengan blog, layak dibagikan, manfaat praktis) dan membuang yang mirip artikel lama;
3. meriset ide terpilih lewat Gemini + Google Search (minimal 3 situs berbeda);
4. menulis draf ±1.000 kata bergaya gussur.com, memeriksa mutunya, dan merevisi sekali bila perlu;
5. menyimpannya sebagai **draft** WordPress dengan kotak catatan (alasan, skor, sumber, usulan judul).

Butuh secret `GEMINI_API_KEY` (dari Google AI Studio). Opsional: variabel repo `GEMINI_MODEL`
(Settings → Secrets and variables → Actions → Variables) untuk memilih model tertentu; kalau kosong,
dipakai model Gemini Flash stabil terbaru.

Jalankan manual: Actions → Draf Artikel Otomatis → Run workflow.

## Uji

```bash
pip install requests pytest
pytest -q
```
