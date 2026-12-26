"""Kenali dan baca draf WordPress hasil impor utas Threads."""
import html
import re

MARKER = "Diimpor otomatis dari Utas Threads"
TITLE_PREFIX = "[Threads]"
FAIL_PREFIX = "Gagal dikembangkan:"
NOTE_PREFIX = "catatan:"

_FAIL_BLOCK = re.compile(
    r"(?:<!-- wp:paragraph[^>]*-->\s*)?(?:<p[^>]*>)?\s*" + re.escape(FAIL_PREFIX)
    + r"[^\n<]*(?:</p>)?(?:\s*<!-- /wp:paragraph -->)?\s*"
)


def is_thread_import(title, raw):
    return MARKER in raw or title.strip().startswith(TITLE_PREFIX)


def _paragraphs(raw):
    text = re.sub(r"<!--.*?-->", "", raw, flags=re.S)
    text = re.sub(r"<br\s*/?>", "\n", text)
    text = re.sub(r"</(?:p|h\d|li|div|blockquote)>|<hr[^>]*>", "\n\n", text)
    text = html.unescape(re.sub(r"<[^>]+>", "", text))
    text = "\n".join(line.strip() for line in text.splitlines())
    return [p.strip() for p in re.split(r"\n{2,}", text) if p.strip()]


def parse(raw):
    """Kembalikan (catatan Agus, teks utas). Catatan hanya baris pertama berawalan "Catatan:"."""
    parts = [p for p in _paragraphs(raw) if not p.startswith((MARKER, FAIL_PREFIX))]
    note = ""
    if parts and parts[0].lower().startswith(NOTE_PREFIX):
        first, _, rest = parts[0].partition("\n")
        note = first[len(NOTE_PREFIX):].strip()
        parts = ([rest] if rest else []) + parts[1:]
    return note, "\n\n".join(parts)


def with_failure(raw, reason):
    """Isi lama dengan satu keterangan gagal di atas; keterangan sebelumnya diganti."""
    reason = html.escape(" ".join(str(reason).split()), quote=False)
    return f"<p>{FAIL_PREFIX} {reason}</p>\n" + _FAIL_BLOCK.sub("", raw)
