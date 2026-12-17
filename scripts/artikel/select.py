"""Pilih ide berskor tertinggi yang tidak mirip artikel lama."""
import re

from artikel.http import ApiError

_STOPWORDS = {
    "dan", "di", "ke", "yang", "untuk", "cara", "tips", "dari", "dengan", "sendiri", "the", "a",
    "panduan", "lengkap", "pemula", "murah", "terbaru",
}
# Ejaan/sinonim yang sering bertukar -> satu bentuk.
_VARIANTS = {"touring": "turing", "bike": "sepeda", "bersepeda": "sepeda", "gowes": "sepeda", "running": "lari"}


def _tokens(text):
    words = (_VARIANTS.get(w, w) for w in re.findall(r"[a-z]+|[0-9]+", text.lower()))
    return {w for w in words if w not in _STOPWORDS and not w.isdigit()}


def too_similar(idea_title, old_title):
    ta, tb = _tokens(idea_title), _tokens(old_title)
    if not ta or len(tb) < 2:  # judul lama satu kata terlalu umum untuk dibandingkan
        return False
    if tb <= ta:  # semua kata penting judul lama ada di ide baru
        return True
    return len(ta & tb) / len(ta | tb) >= 0.5


def _total(idea):
    return sum(int(idea.get(k, 0) or 0) for k in ("fit", "shareable", "useful"))


def choose_idea(ideas, titles):
    ranked = sorted(ideas, key=_total, reverse=True)
    fresh, clashes = [], []
    for idea in ranked:
        clash = next((t for t in titles if too_similar(idea["title"], t)), None)
        if clash:
            clashes.append(f"'{idea['title']}' ~ '{clash}'")
        else:
            fresh.append(idea)
    if not fresh:
        raise ApiError("Semua ide mirip artikel yang sudah ada: " + "; ".join(clashes))
    return fresh[0], fresh[1:]
