"""Markdown -> HTML, dan kotak catatan di atas draf."""
import html as _html
import re

_TAGS = {"b": "strong", "strong": "strong", "i": "em", "em": "em"}


_MARKER = re.compile(r"\[(CEK|PENGALAMAN AGUS):[^\]]*\]")


def marker_warning(markdown):
    """Peringatan untuk kotak catatan bila masih ada penanda yang harus dibereskan."""
    found = _MARKER.findall(markdown)
    if not found:
        return ""
    detail = ", ".join(f"{found.count(k)} [{k}]" for k in ("CEK", "PENGALAMAN AGUS") if k in found)
    return ('<p style="color:#b00020"><strong>JANGAN TERBITKAN DULU: masih ada '
            f"{len(found)} penanda kuning di artikel ({detail}).</strong> Isi atau hapus semuanya.</p>")


def _inline(text):
    kept = []

    def keep(value):
        kept.append(value)
        return f"\x00{len(kept) - 1}\x00"

    text = _html.escape(text, quote=False)
    text = re.sub(r"\\([*_`#\[\]>~|-])", lambda m: keep(m.group(1)), text)
    # Alamat disimpan dulu supaya "_" dan "*" di dalamnya tidak dianggap format.
    text = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)",
                  lambda m: keep(f'<a href="{m.group(2).replace(chr(34), "&quot;")}">') + m.group(1) + keep("</a>"), text)
    text = re.sub(r"https?://[^\s\x00]+", lambda m: keep(m.group(0)), text)
    text = re.sub(r"&lt;(/?)(strong|em|b|i)&gt;", lambda m: f"<{m.group(1)}{_TAGS[m.group(2).lower()]}>", text, flags=re.I)
    text = re.sub(r"&lt;br\s*/?&gt;", "<br>", text, flags=re.I)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"\*\*\*(?=\S)(.+?)(?<=\S)\*\*\*", r"<strong><em>\1</em></strong>", text)
    text = re.sub(r"\*\*(?=\S)(.+?)(?<=\S)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\w)__(?=\S)(.+?)(?<=\S)__(?!\w)", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\w*])\*(?=[^\s*])([^*]+?)(?<=\S)\*(?![\w*])", r"<em>\1</em>", text)
    text = re.sub(r"(?<!\w)_(?=[^\s_])([^_]+?)(?<=\S)_(?!\w)", r"<em>\1</em>", text)
    text = re.sub(r"\s*\*\*(?=\s)|\*\*", "", text)  # tanda tebal tanpa pasangan
    text = _MARKER.sub(r'<mark style="background:#ffd54f">\g<0></mark>', text)
    return re.sub(r"\x00(\d+)\x00", lambda m: kept[int(m.group(1))], text)


def plain(text):
    """Teks tanpa format, untuk judul dan ringkasan."""
    return _html.unescape(re.sub(r"</?(?:strong|em|br|a|mark)\b[^>]*>", "", _inline(text))).strip()


def _cells(line):
    return [_inline(c.strip()) for c in line.strip().strip("|").split("|")]


def _table(rows):
    row = lambda cells, tag: "<tr>" + "".join(f"<{tag}>{c}</{tag}>" for c in cells) + "</tr>"
    return ("<table><thead>" + row(_cells(rows[0]), "th") + "</thead><tbody>"
            + "".join(row(_cells(r), "td") for r in rows[2:]) + "</tbody></table>")


def _heading(marks, text):
    text = re.sub(r"</?strong>", "", _inline(text.rstrip("# ")))
    level = min(max(len(marks), 2), 4)
    return f"<h{level}>{text}</h{level}>"


def to_html(markdown):
    out, para, quote, items = [], [], [], []
    list_open = ""  # tag pembuka daftar yang sedang dikumpulkan
    after_blank = True

    def flush_text():
        if para:
            out.append("<p>" + _inline(" ".join(para)) + "</p>")
            para.clear()
        if quote:
            out.append("<blockquote><p>" + _inline(" ".join(quote)) + "</p></blockquote>")
            quote.clear()

    def flush():
        nonlocal list_open
        flush_text()
        if items:
            out.append(f"<{list_open}>" + "".join(f"<li>{_inline(i)}</li>" for i in items) + f"</{list_open[:2]}>")
            items.clear()
        list_open = ""

    lines = [line.strip() for line in markdown.strip().splitlines()]
    if lines and lines[0].startswith("# "):  # judul artikel; WordPress sudah menampilkannya
        lines = lines[1:]
    i = 0
    while i < len(lines):
        line = lines[i]
        heading = re.match(r"^(#{1,6})\s+(.+)$", line)
        bullet = re.match(r"^[-*+•]\s+(.+)$", line)
        number = re.match(r"^(\d+)[.)]\s+(.+)$", line)
        if not line:
            flush_text()
            after_blank = True
            i += 1
            continue
        if re.match(r"^(-{3,}|\*{3,}|_{3,})$", line):
            flush()
            out.append("<hr>")
        elif line.startswith("|") and i + 1 < len(lines) and re.match(r"^\|?[\s:|-]*-[\s:|-]*$", lines[i + 1]):
            flush()
            end = i
            while end < len(lines) and lines[end].startswith("|"):
                end += 1
            out.append(_table(lines[i:end]))
            i = end - 1
        elif heading:
            flush()
            out.append(_heading(*heading.groups()))
        elif bullet or number:
            flush_text()
            kind = "ul" if bullet else "ol"
            if list_open[:2] != kind:
                flush()
                start = int(number.group(1)) if number else 1
                list_open = kind if start == 1 else f'{kind} start="{start}"'
            items.append(bullet.group(1) if bullet else number.group(2))
        elif line.startswith(">"):
            if not quote:
                flush()
            quote.append(line.lstrip("> "))
        elif items and not after_blank:
            items[-1] += " " + line
        else:
            if items or quote:
                flush()
            para.append(line)
        after_blank = False
        i += 1
    flush()
    return "\n".join(out)


def _score(idea):
    total = sum(int(idea.get(k, 0) or 0) for k in ("fit", "shareable", "useful"))
    return f"{total}/15 (cocok {idea.get('fit')}, layak dibagikan {idea.get('shareable')}, manfaat {idea.get('useful')})"


def note_box(idea, others, sources, titles, meta, issues):
    e = lambda s: _html.escape(str(s))
    parts = [
        '<div style="background:#fff8db;border:1px solid #e6d48a;padding:16px;margin-bottom:24px">',
        "<p><strong>Catatan otomatis (hapus sebelum terbit)</strong></p>",
        f"<p><strong>Ide terpilih:</strong> {e(idea['title'])} — skor {_score(idea)}<br>"
        f"<strong>Alasan:</strong> {e(idea.get('reason', ''))}</p>",
        "<p><strong>Usulan judul:</strong></p><ol>" + "".join(f"<li>{e(t)}</li>" for t in titles) + "</ol>",
        f"<p><strong>Meta description:</strong> {e(meta)}</p>",
    ]
    if others:
        parts.append("<p><strong>Ide lain yang kalah:</strong></p><ul>"
                     + "".join(f"<li>{e(o['title'])} — {_score(o)}</li>" for o in others[:3]) + "</ul>")
    parts.append("<p><strong>Sumber riset:</strong></p><ul>"
                 + "".join(f'<li><a href="{e(s["uri"])}">{e(s["title"])}</a></li>' for s in sources) + "</ul>")
    if issues:
        parts.append("<p><strong>Masalah mutu yang masih tersisa:</strong></p><ul>"
                     + "".join(f"<li>{e(i)}</li>" for i in issues) + "</ul>")
    parts.append("</div>")
    return "\n".join(parts)


def thread_note_box(angle, sources, titles, meta, issues, thread, note="", images=()):
    """Kotak catatan artikel dari utas. Tidak memuat penanda impor, agar tidak diproses ulang."""
    e = lambda s: _html.escape(str(s), quote=False)
    items = lambda xs: "".join(f"<li>{e(x)}</li>" for x in xs)
    parts = [
        '<div style="background:#fff8db;border:1px solid #e6d48a;padding:16px;margin-bottom:24px">',
        "<p><strong>Catatan otomatis (hapus sebelum terbit)</strong></p>",
        f"<p><strong>Dikira:</strong> {e(angle['dikira'])}<br><strong>Ternyata:</strong> {e(angle['ternyata'])}<br>"
        f"<strong>Karena:</strong> {e(angle['karena'])}<br><strong>Bekal pembaca:</strong> {e(angle['bekal'])}</p>",
        f"<p><strong>Usulan judul:</strong></p><ol>{items(titles)}</ol>",
        f"<p><strong>Meta description:</strong> {e(meta)}</p>",
    ]
    if note:
        parts.append(f"<p><strong>Arahanmu:</strong> {e(note)}</p>")
    if angle.get("perbedaan"):
        parts.append(f"<p><strong>Utas dan riset berbeda:</strong></p><ul>{items(angle['perbedaan'])}</ul>")
    if issues:
        parts.append(f"<p><strong>Masalah yang masih tersisa:</strong></p><ul>{items(issues)}</ul>")
    parts.append("<p><strong>Sumber riset:</strong></p><ul>"
                 + "".join(f'<li><a href="{_html.escape(s["uri"])}">{e(s["title"])}</a></li>' for s in sources) + "</ul>")
    parts.append("<p><strong>Utas asli:</strong></p>"
                 + "".join(f"<p>{e(p)}</p>".replace("\n", "<br>") for p in thread.split("\n\n")))
    parts += [f'<p><img src="{_html.escape(u)}" style="max-width:100%"></p>' for u in images]
    parts.append("</div>")
    return "\n".join(parts)
