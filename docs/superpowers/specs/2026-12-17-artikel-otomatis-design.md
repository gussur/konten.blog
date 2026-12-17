# Otomatisasi draf artikel gussur.com — rancangan

## Maksud

Otomatisasi lama yang mencari ide, meriset, dan menulis draf artikel berhenti
(kemungkinan besar Apps Script di akun Google Workspace yang langganannya
dihentikan). Versi baru dibangun di repo konten.blog dan berjalan di GitHub
Actions, sama seperti sinkronisasi Threads.

Kekurangan versi lama yang harus diperbaiki:
1. ide kurang berpotensi viral,
2. bobot manfaat bagi pembaca kurang,
3. gaya tulisan terlalu puitis.

## Konteks blog

gussur.com adalah blog pribadi: perjalanan, lari, sepedaan, dan remeh-temeh
sepanjang perjalanan. Artikel yang paling banyak dibaca adalah tentang
**merakit sepeda turing**: panduan praktis, awet (evergreen), dicari orang lewat
Google, dan ditulis dari pengalaman sendiri.

## Sasaran

- Dua kali seminggu (Senin dan Kamis pagi WIB), satu draf baru masuk ke
  WordPress sebagai **draft** (tidak pernah langsung terbit).
- Ide dipilih berdasarkan skor, bukan acak.
- Setiap draf membawa manfaat praktis yang jelas.
- Gaya mengikuti gussur.com: santai, bercerita, kalimat pendek, humor ringan,
  tidak puitis.

## Bukan sasaran

- Menerbitkan otomatis tanpa disunting Agus.
- Mengejar berita/tren harian yang cepat basi.
- Gambar unggulan otomatis (bisa menyusul).

## Kegagalan walau "jalan"

- Draf berisi fakta karangan tanpa sumber.
- Draf yang terbaca seperti puisi atau esai renungan.
- Topik yang sudah pernah ditulis di blog.
- Kegagalan diam-diam (run hijau tapi tidak menghasilkan apa-apa).

## Alur

1. **Kumpulkan 10–20 calon ide** dari:
   - utas Threads @gussur dengan interaksi tertinggi (Threads API, token yang
     sudah ada);
   - pertanyaan yang sering dicari orang seputar pilar blog (lari, sepeda,
     touring/bikepacking, perjalanan) — saran pencarian Google;
   - pilar evergreen: panduan, perbandingan, pengalaman, kesalahan pemula.
2. **Nilai tiap ide 1–5** pada tiga sumbu:
   - cocok dengan blog dan pengalaman Agus;
   - layak dibagikan/dicari (dicari orang, ada kejutan atau sudut baru,
     evergreen seperti "merakit sepeda turing");
   - manfaat praktis (pembaca bisa langsung memakai sesuatu).
   Ide yang judul/topiknya mirip artikel yang sudah ada di blog dibuang
   (dibandingkan dengan judul pos WordPress).
3. **Riset** ide terpilih: 3–5 sumber nyata dengan tautan; fakta dicatat.
4. **Tulis draf** ±1.000 kata:
   - minimal 3 hal yang bisa langsung dipakai pembaca (langkah, daftar,
     angka, kesalahan yang perlu dihindari);
   - sudut orang pertama, gaya obrolan, kalimat pendek;
   - daftar larangan: metafora bertumpuk, kalimat mendayu, kata-kata klise
     renungan;
   - bagian bertanda `[PENGALAMAN AGUS: ...]` di tempat Agus perlu menambah
     cerita sendiri (AI tidak mengarang pengalaman pribadi).
5. **Simpan ke WordPress sebagai draft**, dengan kotak catatan di atas:
   alasan ide dipilih, skor, calon ide lain yang kalah, dan daftar sumber.
   Juga 3 usulan judul dan meta description.

## Pendekatan yang dipertimbangkan

1. **GitHub Actions di konten.blog** (dipilih): secret WordPress dan Threads
   sudah ada, gagalnya terlihat (run merah + email), tidak bergantung pada
   Google Workspace.
2. Google Apps Script di akun Gmail pribadi: dekat dengan Sheets, tapi
   rapuh terhadap perubahan akun seperti yang baru terjadi, dan sulit dipantau.
3. Menghidupkan aplikasi my-blog-ai dan memicunya terjadwal: aplikasinya
   dirancang untuk dipakai manual (unggah file/URL), bukan untuk berjalan sendiri.

## Keputusan teknis (keputusan Claude, bisa dikoreksi)

- Model AI: **Gemini** lewat API, memakai fitur Google Search grounding untuk
  riset dan sumber. Alasannya: Agus sudah punya kunci Gemini (dipakai
  my-blog-ai) dan ada kuota gratis. Nama model diatur lewat variabel supaya
  mudah diganti.
- Secret baru: `GEMINI_API_KEY`.
- Kegagalan API apa pun membuat run merah dengan pesan yang jelas, seperti
  sinkronisasi Threads.

## Diserahkan ke pembangun

- Struktur file skrip dan prompt.
- Format kotak catatan di draf.
- Cara membandingkan kemiripan topik dengan artikel lama.
