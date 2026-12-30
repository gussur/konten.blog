"""Teks prompt untuk Gemini: gaya gussur.com, penilaian ide, riset, tulis, revisi."""
import json

BLOG_CONTEXT = (
    "gussur.com adalah blog pribadi Agus Surono: perjalanan, lari, sepedaan, dan remeh-temeh "
    "sepanjang perjalanan. Artikel terlaris sepanjang masa adalah tentang merakit sepeda turing: "
    "panduan praktis, awet (evergreen), dicari orang lewat Google, ditulis dari pengalaman sendiri."
)

STYLE_GUIDE = """GAYA TULISAN gussur.com:
- Orang pertama ("aku"/"saya"), seperti ngobrol di warung kopi dengan teman.
- Santai dan humoris; humor muncul spontan, bukan dipaksakan.
- Variasi kalimat: pendek menohok ("Nanjak lagi!", "Ya benar juga sih") diselingi kalimat naratif
  yang lebih panjang untuk menggambarkan perjalanan.
- Boleh sesekali kata Jawa/Sunda atau interjeksi ("Waduh", "Busettt") bila wajar.
- Lugas dan konkret: angka, nama barang, harga, jarak, waktu. Bukan renungan.
- TIDAK PUITIS: maksimal satu kiasan per bagian, tanpa kalimat mendayu, tanpa filsafat kosong.
- Tidak menggurui; berbagi apa yang berhasil dan apa yang gagal."""

BANNED_PHRASES = [
    "sejatinya",
    "hakikatnya",
    "dalam diam",
    "menyapa jiwa",
    "bisikan",
    "sang waktu",
    "relung",
    "syahdu",
    "merajut",
    "menyusuri lorong",
    "semesta",
    "senja yang",
]

TAKEAWAY_HEADING = "## Yang bisa langsung kamu pakai"

TITLE_RULES = """ATURAN JUDUL (berlaku untuk ketiga usulan):
- Judul menyebut isinya terang-terangan: apa yang dibahas dan untuk siapa. Pembaca tahu isinya tanpa membuka.
- Sebisa mungkin memuat kata kunci yang diketik orang di Google, di bagian depan.
- Maksimal 65 karakter. Tanpa kiasan, metafora, permainan kata, atau kalimat puitis.
- Boleh memakai angka, harga, jarak, atau "cara", "panduan", "daftar", "pengalaman".
- Contoh BURUK: "Membawa Rumah di Atas Sadel", "Jejak Roda di Tanah Sunyi".
- Contoh BAIK: "Cara Packing Bikepacking: Daftar Barang dan Beratnya",
  "Merakit Sepeda Turing Sendiri: Komponen dan Urutannya".
- Usulan pertama adalah yang paling lugas; itu yang dipakai sebagai judul draf."""


def scoring_prompt(candidates, titles):
    return f"""{BLOG_CONTEXT}

Berikut calon ide dari utas Threads Agus yang paling banyak disukai dan dari saran pencarian Google:
{json.dumps(candidates, ensure_ascii=False, indent=1)}

Judul artikel yang SUDAH ADA di blog (jangan usulkan topik yang mirip):
{json.dumps(titles, ensure_ascii=False)}

Tugas: usulkan maksimal 5 ide artikel baru yang paling berpotensi dibaca dan dibagikan.
Contoh patokan ide bagus: "merakit sepeda turing" (praktis, evergreen, dicari orang).
Judul ide ditulis lugas berisi kata kunci, tanpa kiasan (bukan "Membawa Rumah di Atas Sadel").
Hindari berita/tren yang cepat basi. Ide harus bisa ditulis dari sudut pengalaman pribadi Agus.

Beri skor 1-5 untuk:
- fit: cocok dengan blog dan pengalaman Agus
- shareable: dicari orang di Google / layak dibagikan / ada sudut baru
- useful: pembaca bisa langsung memakai sesuatu setelah membaca

Jawab JSON: {{"ideas": [{{"title": str, "angle": str, "keyword": str, "fit": int,
"shareable": int, "useful": int, "reason": str}}]}}"""


def research_prompt(idea):
    return f"""Riset untuk artikel blog berbahasa Indonesia berjudul kerja "{idea['title']}"
(sudut: {idea.get('angle', '')}; kata kunci: {idea.get('keyword', '')}).

Cari di web dan tulis catatan riset berupa poin-poin fakta konkret: angka, harga di Indonesia,
langkah, spesifikasi, kesalahan umum, dan tips dari praktisi. Setiap poin sebutkan sumbernya.
Jangan menulis artikel; hanya catatan fakta."""


def writing_prompt(idea, notes, sources):
    return f"""{BLOG_CONTEXT}

{STYLE_GUIDE}

Kata/frasa TERLARANG: {", ".join(BANNED_PHRASES)}.

Tulis artikel blog ±1.000 kata (800-1.300 kata) dalam Markdown.
Judul kerja: "{idea['title']}". Sudut: {idea.get('angle', '')}. Kata kunci: {idea.get('keyword', '')}.

Aturan isi:
- Hanya pakai fakta dari catatan riset di bawah. Jangan mengarang angka atau kejadian.
- Jangan mengarang pengalaman pribadi Agus. Di tempat yang butuh cerita pribadi, tulis penanda
  [PENGALAMAN AGUS: apa yang perlu diceritakan di sini].
- Wajib ada bagian berjudul persis "{TAKEAWAY_HEADING}" berisi minimal 3 butir daftar ("- ...")
  yang bisa langsung dipraktikkan pembaca.
- Pakai subjudul "##". Kalimat rata-rata pendek (di bawah 20 kata).

Catatan riset:
{notes}

Sumber: {json.dumps(sources, ensure_ascii=False)}

{TITLE_RULES}

Jawab JSON: {{"titles": [3 usulan judul], "meta_description": str (maks 155 karakter),
"markdown": str}}"""


def revision_prompt(article, issues):
    return f"""{STYLE_GUIDE}

Kata/frasa TERLARANG: {", ".join(BANNED_PHRASES)}.

Artikel berikut punya masalah:
{chr(10).join("- " + i for i in issues)}

Perbaiki semua masalah itu tanpa menambah fakta baru dan tanpa menghapus penanda [PENGALAMAN AGUS: ...].
Pertahankan bagian "{TAKEAWAY_HEADING}" dengan minimal 3 butir.

{TITLE_RULES}

Artikel (JSON):
{json.dumps(article, ensure_ascii=False)}

Jawab JSON dengan bentuk yang sama: {{"titles": [...], "meta_description": str, "markdown": str}}"""
