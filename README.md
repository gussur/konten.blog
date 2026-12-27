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

Butuh secret `VERTEX_API_KEY`: kunci Vertex AI yang sama dengan di repo `threads-scheduler`. Dipakai juga
oleh `Utas Jadi Artikel`. Opsional: variabel repo `VERTEX_MODEL` untuk memilih model lain; kalau kosong,
dipakai `gemini-3.5-flash`. Secret dan variabel `GEMINI_*` yang lama tidak dipakai lagi.

Jalankan manual: Actions → Draf Artikel Otomatis → Run workflow.

## Utas menjadi artikel

Workflow `Utas Jadi Artikel` (tiap jam) mengembangkan draf utas pilihanmu menjadi artikel 600-1.200 kata.

1. Di WordPress, buka draf `[Threads] ...` yang layak jadi artikel.
2. Bila mau memberi arahan, tulis `Catatan: ...` (satu baris) di paling atas.
3. Ubah statusnya menjadi **Tertunda** (Pending Review), lalu simpan.
4. Setelah diproses, isinya berganti menjadi artikel dan statusnya kembali **Draf**. Tidak pernah terbit sendiri.

Sebelum terbit:

- hapus kotak catatan di atas (berisi sudut, usulan judul, sumber, dan utas asli);
- bereskan semua penanda kuning; jumlahnya tertulis merah di paling atas draf;
- periksa bagian bertanda `[CEK: ...]`, yaitu fakta yang sudah dicari ulang otomatis tetapi tetap tidak ditemukan;
- isi atau hapus `[PENGALAMAN AGUS: ...]`.

Bila muncul `Gagal dikembangkan: ...` di atas draf, utasnya tidak berubah. Untuk mencoba lagi, tandai
Tertunda sekali lagi. Paling banyak dua utas diproses per run, dan jadwal GitHub bisa terlambat; supaya
segera, jalankan manual: Actions → Utas Jadi Artikel → Run workflow.

## Uji

```bash
pip install requests pytest
pytest -q
```
