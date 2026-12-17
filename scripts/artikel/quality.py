"""Pemeriksa mutu draf: panjang, gaya puitis, butir manfaat, panjang kalimat."""
import re

from artikel.prompts import BANNED_PHRASES

MIN_WORDS, MAX_WORDS = 800, 1300
MIN_TAKEAWAYS = 3
MAX_AVG_SENTENCE = 22


def _takeaway_items(markdown):
    m = re.search(r"^##+ .*Yang bisa langsung.*$", markdown, re.M | re.I)
    if not m:
        return 0
    section = re.split(r"^##+ ", markdown[m.end():], maxsplit=1, flags=re.M)[0]
    return len(re.findall(r"^\s*(?:-|\*|\d+\.)\s+\S", section, re.M))


def check_draft(markdown):
    issues = []
    prose = re.sub(r"^#+ .*$", "", markdown, flags=re.M)
    words = len(prose.split())
    if not MIN_WORDS <= words <= MAX_WORDS:
        issues.append(f"Panjang {words} kata; harus {MIN_WORDS}-{MAX_WORDS} kata.")
    low = markdown.lower()
    for phrase in BANNED_PHRASES:
        if phrase in low:
            issues.append(f"Memakai frasa puitis terlarang: '{phrase}'.")
    n = _takeaway_items(markdown)
    if n < MIN_TAKEAWAYS:
        issues.append(f"Bagian 'Yang bisa langsung kamu pakai' hanya {n} butir; minimal {MIN_TAKEAWAYS}.")
    sentences = [s for s in re.split(r"[.!?]+\s", prose) if s.split()]
    if sentences:
        avg = sum(len(s.split()) for s in sentences) / len(sentences)
        if avg > MAX_AVG_SENTENCE:
            issues.append(f"Rata-rata kalimat {avg:.0f} kata; terlalu panjang (maks {MAX_AVG_SENTENCE}).")
    return issues
