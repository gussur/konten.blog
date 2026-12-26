"""Markdown sederhana -> HTML, dan kotak catatan di atas draf."""
import html as _html
import re


def _inline(text):
    text = _html.escape(text, quote=False)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r'<a href="\2">\1</a>', text)
    return text


def to_html(markdown):
    out, para, lst = [], [], None

    def flush_para():
        if para:
            out.append("<p>" + _inline(" ".join(para)) + "</p>")
            para.clear()

    def flush_list():
        nonlocal lst
        if lst:
            tag, items = lst
            out.append(f"<{tag}>" + "".join(f"<li>{_inline(i)}</li>" for i in items) + f"</{tag}>")
            lst = None

    for raw in markdown.splitlines():
        line = raw.strip()
        h = re.match(r"^(#{2,3}) (.+)$", line)
        ul = re.match(r"^[-*] (.+)$", line)
        ol = re.match(r"^\d+\. (.+)$", line)
        if h:
            flush_para(); flush_list()
            level = len(h.group(1))
            out.append(f"<h{level}>{_inline(h.group(2))}</h{level}>")
        elif ul or ol:
            flush_para()
            tag = "ul" if ul else "ol"
            if not lst or lst[0] != tag:
                flush_list()
                lst = (tag, [])
            lst[1].append((ul or ol).group(1))
        elif not line:
            flush_para(); flush_list()
        else:
            flush_list()
            para.append(line)
    flush_para(); flush_list()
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
