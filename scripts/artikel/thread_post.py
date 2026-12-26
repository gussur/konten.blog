"""Kenali dan baca draf WordPress hasil impor utas Threads."""
import html
import re

MARKER = "Diimpor otomatis dari Utas Threads"
TITLE_PREFIX = "[Threads]"
FAIL_PREFIX = "Gagal dikembangkan:"

_NOTE = re.compile(r"catatan\s*:\s*", re.I)
_FAIL_LINE = re.compile(re.escape(FAIL_PREFIX) + r"[^\n<]*(?:<br\s*/?>\s*)?")
_EMPTY_P = re.compile(r"(?:<!-- wp:paragraph[^>]*-->\s*)?<p[^>]*>\s*</p>(?:\s*<!-- /wp:paragraph -->)?\s*")
_IMG = re.compile(r"<img\b[^>]*?\bsrc=[\"'](https?://[^\"']+)[\"']", re.I)


def is_thread_import(title, raw):
    return MARKER in raw or title.strip().startswith(TITLE_PREFIX)


def _link(match):
    url, label = match.group(1), match.group(2)
    return label if url in label else f"{label} ({url})"


def _paragraphs(raw):
    text = re.sub(r"<!--.*?-->", "", raw, flags=re.S)
    text = re.sub(r"<a\b[^>]*?\bhref=[\"'](https?://[^\"']+)[\"'][^>]*>(.*?)</a>", _link, text, flags=re.S)
    text = re.sub(r"<br\s*/?>", "\n", text)
    text = re.sub(r"</(?:p|h\d|li|div|blockquote)>|<hr[^>]*>", "\n\n", text)
    text = html.unescape(re.sub(r"</?[A-Za-z][^>]*>", "", text))  # "<" biasa, mis. "pace < 6", bukan tag
    lines = [line.strip() for line in text.splitlines()]
    text = "\n".join(line for line in lines if not line.startswith((MARKER, FAIL_PREFIX)))
    return [p.strip() for p in re.split(r"\n{2,}", text) if p.strip()]


def parse(raw):
    """Kembalikan (catatan Agus, teks utas). Catatan hanya baris pertama berawalan "Catatan:"."""
    parts, note = _paragraphs(raw), ""
    found = _NOTE.match(parts[0]) if parts else None
    if found:
        note, _, rest = parts[0][found.end():].partition("\n")
        parts = ([rest] if rest else []) + parts[1:]
    return note.strip(), "\n\n".join(parts)


def images(raw):
    """Alamat gambar yang disisipkan di draf."""
    return [html.unescape(u) for u in _IMG.findall(raw)]


def with_failure(raw, reason):
    """Isi lama dengan satu keterangan gagal di atas; keterangan sebelumnya diganti."""
    reason = html.escape(" ".join(str(reason).split()), quote=False)
    old, removed = _FAIL_LINE.subn("", raw)
    if removed:
        old = _EMPTY_P.sub("", old, count=1)
    return f"<p>{FAIL_PREFIX} {reason}</p>\n" + old
