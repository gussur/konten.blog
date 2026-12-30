"""Pemeriksa mutu draf: panjang, gaya puitis, butir manfaat, panjang kalimat."""
import re

from artikel.prompts import BANNED_PHRASES

MIN_WORDS, MAX_WORDS = 800, 1300
MIN_TAKEAWAYS = 3
MAX_AVG_SENTENCE = 22
THREAD_MIN_WORDS, THREAD_MAX_WORDS = 600, 1200
MAX_OVERLAP = 0.25
CLOSING_WORDS = 150
ARITHMETIC = re.compile(r"\b(?:angka|jumlah|selisih)\b[^.\n]{0,40}\b(?:didapat|diperoleh|dihitung) dari\b"
                        r"|\bdihitung dengan (?:mengurangi|menjumlahkan|membagi|mengalikan)\b", re.I)
PREACHY = [
    "mengajarkan kita", "mengingatkan kita", "mengajarkan bahwa", "pelajaran berharga", "bagi kita yang",
    "mari kita", "hikmah", "sudah sepatutnya", "sudah seharusnya", "tidak seharusnya", "menjadi bukti nyata",
]
RUN = 6  # jumlah kata berurutan yang dianggap salinan


def _takeaway_items(markdown):
    m = re.search(r"^##+ .*Yang bisa langsung.*$", markdown, re.M | re.I)
    if not m:
        return 0
    section = re.split(r"^##+ ", markdown[m.end():], maxsplit=1, flags=re.M)[0]
    return len(re.findall(r"^\s*(?:-|\*|\d+\.)\s+\S", section, re.M))


def check_draft(markdown, min_words=MIN_WORDS, max_words=MAX_WORDS, takeaway=True):
    issues = []
    prose = re.sub(r"^#+ .*$", "", markdown, flags=re.M)
    words = len(prose.split())
    if not min_words <= words <= max_words:
        issues.append(f"Panjang {words} kata; harus {min_words}-{max_words} kata.")
    low = markdown.lower()
    for phrase in BANNED_PHRASES:
        if re.search(rf"\b{re.escape(phrase)}\b", low):
            issues.append(f"Memakai frasa puitis terlarang: '{phrase}'.")
    n = _takeaway_items(markdown)
    if takeaway and n < MIN_TAKEAWAYS:
        issues.append(f"Bagian 'Yang bisa langsung kamu pakai' hanya {n} butir; minimal {MIN_TAKEAWAYS}.")
    sentences = [s for s in re.split(r"[.!?]+\s", prose) if s.split()]
    if sentences:
        avg = sum(len(s.split()) for s in sentences) / len(sentences)
        if avg > MAX_AVG_SENTENCE:
            issues.append(f"Rata-rata kalimat {avg:.0f} kata; terlalu panjang (maks {MAX_AVG_SENTENCE}).")
    return issues


def _words(text):
    return re.findall(r"\w+", re.sub(r"^#+ .*$", "", text, flags=re.M).lower())


def overlap(markdown, thread):
    """Bagian kata artikel yang termasuk rangkaian RUN kata yang juga ada di utas (0-1)."""
    art, src = _words(markdown), _words(thread)
    if not art:
        return 0.0
    runs = {tuple(src[i:i + RUN]) for i in range(len(src) - RUN + 1)}
    copied = set()
    for i in range(len(art) - RUN + 1):
        if tuple(art[i:i + RUN]) in runs:
            copied.update(range(i, i + RUN))
    return len(copied) / len(art)


def _story_markers(markdown, thread):
    """Penanda pengalaman yang isinya sebenarnya sudah diceritakan di utas."""
    return [m for m in re.findall(r"\[PENGALAMAN AGUS:([^\]]*)\]", markdown) if overlap(m, thread) > 0]


def check_thread_article(markdown, thread):
    issues = check_draft(markdown, THREAD_MIN_WORDS, THREAD_MAX_WORDS, takeaway=False)
    share = overlap(markdown, thread)
    if share > MAX_OVERLAP:
        issues.append(f"Kemiripan dengan utas {share:.0%}; maksimal {MAX_OVERLAP:.0%}.")
    if _story_markers(markdown, thread):
        issues.append("Penanda [PENGALAMAN AGUS] berisi cerita yang sudah ada di utas; "
                      "tulis ceritanya langsung sebagai kalimat biasa, tanpa penanda.")
    shown = ARITHMETIC.search(markdown)
    if shown:
        issues.append(f"Penjelasan hitungan yang tidak perlu (\"{shown.group(0)}\"); tulis hasilnya saja.")
    closing = " ".join(markdown.lower().split()[-CLOSING_WORDS:])
    preachy = [p for p in PREACHY if p in closing]
    if preachy:
        issues.append(f"Penutup bernada petuah ({', '.join(preachy)}); tutup dengan fakta terakhir, "
                      "pertanyaan yang masih terbuka, atau hal yang bisa dipakai pembaca.")
    return issues
