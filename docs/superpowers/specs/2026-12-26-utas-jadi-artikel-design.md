# Utas menjadi artikel — rancangan

Status: disetujui Agus, 26 Desember 2026

## Maksud

Utas Threads @gussur sekarang ditempel apa adanya ke WordPress, sehingga blog hanya
merangkum Threads. Agus ingin artikel yang memberi pencerahan seperti utasnya, dan
ingin memilih sendiri idenya.

Rancangan ini mengembangkan utas pilihan Agus menjadi artikel yang berdiri sendiri.
Penyaringan ide tidak perlu dibuat: utas yang tayang sudah disetujui Agus.

**Berhasil bila:** pembaca utas mendapat hal baru di artikelnya, dan Agus cukup
menyunting, tidak menulis ulang.

**Gagal walau "jalan":** artikel hanya utas yang dipanjangkan, ada fakta atau
pengalaman karangan, atau gayanya kembali puitis.

## Keadaan sekarang

- `scripts/sync_threads.py` (tiap jam) menerbitkan utas terbaru ke Instagram dan membuat
  draf WordPress `[Threads] ...` berisi gabungan utas.
- Sembilan artikel terbit antara 17 September dan 17 Desember 2026 masih berisi tempelan
  itu, masing-masing 304-471 kata.
- `scripts/make_article.py` (Senin dan Kamis) sudah punya riset Google Search, pemeriksa
  mutu, dan kotak catatan yang bisa dipakai ulang.
- Otomatisasi 4 draf harian di `portal-berita` dimatikan pada 26 Desember 2026.

## Pendekatan

1. **Pilih di WordPress (dipilih Agus).** Draf utas tetap masuk; yang ditandai Tertunda
   dikembangkan. Bisa dari ponsel, tanpa layanan atau secret baru. Kekurangannya, ada
   jeda sampai pemeriksaan berikutnya.
2. Semua utas otomatis menjadi artikel. Tanpa kerja, tetapi tidak semua utas punya bahan
   untuk artikel, dan pilihan tidak lagi di tangan Agus.
3. Kolom penanda di Google Sheet antrian. Dekat dengan persetujuan utas, tetapi repo ini
   perlu akses ke Sheet yang juga menyimpan token.

## Alur

1. Utas tayang. Sinkronisasi membuat draf `[Threads] ...` seperti biasa.
2. Agus mengubah status draf itu menjadi **Tertunda** (Pending Review). Arahan boleh
   ditulis di baris paling atas dengan awalan `Catatan:`.
3. Workflow baru berjalan tiap jam, atau dijalankan manual. Ia hanya mengambil pos
   Tertunda yang memuat penanda impor Threads, paling banyak dua per run. Pos Tertunda
   lain tidak pernah disentuh.
4. Sistem menyusun sudut, meriset, menulis, lalu memeriksa.
5. Isi draf diganti dengan artikel dan statusnya kembali **Draf**. Teks utas asli tetap
   disimpan di kotak catatan. Sistem tidak pernah menerbitkan.

## Menyusun sudut

Sebelum menulis, sistem harus bisa mengisi:

- **Dikira / ternyata / karena:** "Orang mengira X, ternyata Y, karena Z."
- **Tambahan:** minimal tiga hal bersumber yang tidak ada di utas, misalnya penyebab,
  hitungan, kasus pembanding, aturan resmi, atau data.
- **Bekal pembaca:** satu hal yang bisa dipakai atau dipahami setelah membaca.

Jika tidak bisa diisi, artikel tidak ditulis. Draf kembali berstatus Draf, utasnya utuh,
dengan keterangan apa yang kurang.

Contoh dari utas COP Jakarta Running Festival:

```
Dikira    : batas 2 jam di km 10,5 longgar, cukup pace 11:25.
Ternyata  : melewati garis start 20 menit setelah bendera berarti
            butuh sekitar 9:31.
Karena    : jam berjalan sejak bendera, bukan sejak kaki melewati garis.
Tambahan  : (dari riset) aturan COP lomba lain, alasan jalan harus
            dibuka kembali, pengaruh wave start.
Bekal     : cara menghitung batas aman dari posisi start sendiri.
```

## Riset

- Memakai riset Gemini + Google Search yang ada: minimal tiga situs berbeda.
- Fakta di utas ikut diperiksa. Bila riset berbeda dengan utas, sistem tidak diam-diam
  memilih; perbedaannya ditulis di kotak catatan.

## Aturan menulis

- 600-1.200 kata, mengikuti bahan.
- Kalimat pertama adalah kejadian atau angka, bukan pengantar.
- Artikel harus utuh bagi orang yang belum membaca utasnya. Kalimat utas boleh dipakai,
  tetapi bukan sekadar disambung.
- Lugas, kalimat pendek, subjudul yang memberi tahu isi. Maksimal satu kiasan per bagian.
- Ditutup dengan bekal pembaca, bukan petuah. Tidak wajib berupa daftar.
- Gaya mengikuti utas itu sendiri, termasuk pilihan "aku" atau "saya", ditambah dua contoh
  pilihan Agus: "Satu Setengah Kilometer Sebelum Garis Finis" dan "Yuk, Merakit Sepeda
  Touring".
- Tidak mengarang pengalaman: pakai penanda `[PENGALAMAN AGUS: ...]` yang sudah ada.
- Orang biasa yang sengaja tidak dinamai di utas juga tidak dinamai di artikel.

## Pemeriksaan sebelum disimpan

1. Panjang, frasa terlarang, dan panjang kalimat, dengan `quality.py` yang ada.
2. **Bukan tempelan:** paling banyak 25% isi artikel boleh sama dengan utas.
3. **Fakta:** panggilan AI terpisah mencocokkan angka, nama, tanggal, dan kutipan dengan
   catatan riset dan utas. Yang tidak ditemukan ditandai `[CEK: ...]`.
4. Bila ada masalah, revisi satu kali. Sisa masalah ditulis di kotak catatan.

Kotak catatan juga memuat sudut, tiga usulan judul, meta description, dan sumber.

## Kegagalan

- Riset atau Gemini gagal: draf kembali ke status Draf, utas utuh, alasan di bagian atas,
  dan run merah. Untuk mencoba lagi, tandai Tertunda sekali lagi.
- WordPress gagal menyimpan: status tetap Tertunda, run merah, dicoba run berikutnya.
- Draf disunting Agus saat sistem sedang menulis: hasil tidak ditimpakan, dicoba run
  berikutnya dengan isi terbaru.

## Batasan

- Python, `requests`, dan secret WordPress yang sudah ada. Gemini dipanggil lewat Vertex AI dengan
  secret `VERTEX_API_KEY` (keputusan Agus, 26 Desember 2026), karena riset lewat kunci AI Studio
  selalu ditolak dengan galat kuota 429.
- Repo publik: log hanya memuat ID pos dan hasil, bukan judul atau isi draf.
- Jadwal GitHub bisa terlambat, kadang beberapa jam. Untuk segera, jalankan manual.

## Di luar cakupan

- Instagram, `threads-scheduler`, dan berita saham tidak berubah.
- Artikel Senin dan Kamis tetap berjalan dengan gaya dan aturannya sendiri.
- Sembilan artikel tempelan yang sudah terbit tidak diubah.
- Gambar unggulan dan penerbitan otomatis.

## Diserahkan ke pembangun

- Susunan file, prompt, dan cara mengukur kemiripan dengan utas.
- Penanda impor yang tahan terhadap penyuntingan di editor WordPress. Draf lama yang
  hanya memuat kalimat "Diimpor otomatis dari Utas Threads" tetap harus dikenali.
- Uji otomatis untuk pemilihan pos, jalur gagal, draf yang berubah, dan batas kemiripan.
