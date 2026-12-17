"""Pilih ide berskor tertinggi yang tidak mirip artikel lama."""
import re

from artikel.http import ApiError

_STOPWORDS = {"dan", "di", "ke", "yang", "untuk", "cara", "tips", "dari", "dengan", "sendiri", "the", "a"}


def _tokens(text):
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in _STOPWORDS}


def too_similar(a, b):
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return False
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
