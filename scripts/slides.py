"""Tata letak slide carousel Instagram dari utas Threads.

- Semua bagian utas dimuat ke maksimal 10 slide (batas Instagram API):
  bagian pendek digabung dalam satu slide, ukuran huruf turun bila perlu.
- Sampul memakai huruf besar yang menyesuaikan panjang teks; kalau teks
  pertama terlalu panjang, hanya kalimat pembuka yang jadi judul dan
  sisanya pindah ke slide berikutnya.
"""
import io
import re

import requests
from PIL import Image, ImageDraw, ImageFont

MAX_SLIDES = 10
SIZE = 1080
LEFT, RIGHT = 90, 990
TOP, BOTTOM = 175, 925  # area isi, di antara garis header dan footer
BOX_W, BOX_H = RIGHT - LEFT, BOTTOM - TOP

SERIF = "font_serif.ttf"
SANS = "font_sans.ttf"

COVER_SIZES = list(range(72, 51, -2))      # 72 .. 52 px
COVER_MIN_SIZES = list(range(50, 39, -2))  # dipakai hanya untuk 1 kalimat
COVER_MAX_LINES = 6                        # sampul = judul, bukan paragraf
BODY_SIZES = [38, 36, 34, 32, 30, 28, 26]

_font_cache = {}


def font(path, size):
    key = (path, size)
    if key not in _font_cache:
        _font_cache[key] = ImageFont.truetype(path, size)
    return _font_cache[key]


def line_h(size):
    return round(size * 1.45)


def para_gap(size):
    return round(size * 0.6)


def post_gap(size):
    return round(size * 1.6)


# ------------------------------------------------------------- pembungkus teks

def wrap(text, f, max_w=BOX_W):
    """Bungkus teks per piksel. Hasil: daftar paragraf, tiap paragraf daftar baris."""
    paragraphs = []
    for para in (p.strip() for p in text.split("\n")):
        if not para:
            continue
        lines, cur = [], ""
        for word in para.split():
            trial = f"{cur} {word}".strip()
            if f.getlength(trial) <= max_w or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = word
        if cur:
            lines.append(cur)
        paragraphs.append(lines)
    return paragraphs


def block_height(paragraphs, size):
    n_lines = sum(len(p) for p in paragraphs)
    if not n_lines:
        return 0
    return n_lines * line_h(size) + (len(paragraphs) - 1) * para_gap(size)


def split_sentences(text):
    parts = re.split(r"(?<=[.!?…])\s+|\n+", text.strip())
    return [p.strip() for p in parts if p.strip()]


# ------------------------------------------------------------------- sampul

def cover_fits(text, size):
    paras = wrap(text, font(SERIF, size))
    return (sum(len(p) for p in paras) <= COVER_MAX_LINES
            and block_height(paras, size) <= BOX_H)


def plan_cover(text):
    """Kembalikan (teks_judul, ukuran, sisa_teks_untuk_isi)."""
    for size in COVER_SIZES:
        if cover_fits(text, size):
            return text, size, ""

    sentences = split_sentences(text)
    for k in range(len(sentences) - 1, 0, -1):
        head = " ".join(sentences[:k])
        for size in COVER_SIZES:
            if cover_fits(head, size):
                return head, size, " ".join(sentences[k:])

    first = sentences[0] if sentences else text
    rest = " ".join(sentences[1:])
    for size in COVER_SIZES + COVER_MIN_SIZES:
        if cover_fits(first, size):
            return first, size, rest

    # Kalimat pertama pun terlalu panjang: potong per kata.
    size = COVER_MIN_SIZES[-1]
    words = first.split()
    for n in range(len(words) - 1, 0, -1):
        head = " ".join(words[:n]) + "…"
        if cover_fits(head, size):
            remaining = "…" + " ".join(words[n:])
            return head, size, f"{remaining} {rest}".strip()
    return first, size, rest


# -------------------------------------------------------------------- isi

def pack_body(posts, size, max_slides=None):
    """Kemas bagian-bagian utas ke slide. Tiap slide = daftar blok paragraf.

    Bagian yang terlalu panjang untuk satu slide dipecah per baris.
    """
    f = font(SANS, size)
    slides, cur, cur_h = [], [], 0

    def flush():
        nonlocal cur, cur_h
        if cur:
            slides.append(cur)
        cur, cur_h = [], 0

    for post in posts:
        paras = wrap(post, f)
        if not paras:
            continue
        h = block_height(paras, size)
        extra = h + (post_gap(size) if cur else 0)
        if cur_h + extra <= BOX_H:
            cur.append(paras)
            cur_h += extra
            continue
        flush()
        if h <= BOX_H:
            cur, cur_h = [paras], h
            continue
        # Pecah bagian panjang ke beberapa slide.
        chunk, chunk_h = [], 0
        for para in paras:
            started = False
            for line in para:
                add = line_h(size) + (para_gap(size) if chunk and not started else 0)
                if chunk_h + add > BOX_H:
                    slides.append([chunk])
                    chunk, chunk_h, started, add = [], 0, False, line_h(size)
                if not started:
                    chunk.append([])
                    started = True
                chunk[-1].append(line)
                chunk_h += add
        cur, cur_h = [chunk], block_height(chunk, size)
    flush()
    return slides


def plan_carousel(chain):
    """Rencana lengkap: [(jenis, ukuran, isi), ...], maksimal 10 slide."""
    cover_text, cover_size, rest = plan_cover(chain[0])
    body_posts = ([rest] if rest else []) + [t for t in chain[1:] if t.strip()]
    room = MAX_SLIDES - 1

    plan = [("cover", cover_size, wrap(cover_text, font(SERIF, cover_size)))]
    if not body_posts:
        return plan

    # Kalau muat, satu bagian utas = satu slide (paling enak dibaca).
    if len(body_posts) <= room:
        for size in BODY_SIZES:
            singles = [[wrap(p, font(SANS, size))] for p in body_posts]
            if all(block_height(s[0], size) <= BOX_H for s in singles):
                return plan + [("body", size, s) for s in singles]

    # Kalau tidak, gabungkan bagian-bagian pendek dalam satu slide.
    for size in BODY_SIZES:
        slides = pack_body(body_posts, size)
        if len(slides) <= room:
            break
    else:
        print(f"Peringatan: utas terlalu panjang; hanya {room} slide isi yang dimuat.")
        slides = slides[:room]
        slides[-1].append([["Selengkapnya di gussur.com"]])

    plan += [("body", size, s) for s in slides]
    return plan


# ----------------------------------------------------------------- render

def _background(photo_url):
    if photo_url:
        r = requests.get(photo_url, timeout=60)
        r.raise_for_status()
        raw = Image.open(io.BytesIO(r.content)).convert("RGB")
        w, h = raw.size
        m = min(w, h)
        left, top = (w - m) / 2, (h - m) / 2
        img = raw.crop((left, top, left + m, top + m)).resize((SIZE, SIZE))
        overlay = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 150))
        img.paste(overlay, (0, 0), overlay)
        return img, ("#FFFFFF", "#E0E0E0", "#888888")
    img = Image.new("RGB", (SIZE, SIZE), color="#FAF8F5")
    return img, ("#1A1A1A", "#555555", "#E2E0DC")


def render(plan, photo_url=None, prefix="slide"):
    """Gambar setiap slide ke JPEG. Kembalikan daftar nama file."""
    header = font(SANS, 24)
    total = len(plan)
    files = []
    for idx, (kind, size, content) in enumerate(plan):
        img, (text_c, sub_c, line_c) = _background(photo_url if idx == 0 else None)
        draw = ImageDraw.Draw(img)

        draw.text((LEFT, 80), "gussur.com — Laju Laku Lalu", fill=sub_c, font=header)
        draw.text((RIGHT, 80), f"{idx + 1}/{total}", fill=sub_c, font=header, anchor="ra")
        draw.line([(LEFT, 130), (RIGHT, 130)], fill=line_c, width=2)
        draw.line([(LEFT, 950), (RIGHT, 950)], fill=line_c, width=2)
        draw.text((RIGHT, 980), "@gussur", fill=sub_c, font=header, anchor="ra")
        if idx == 0 and total > 1:
            draw.text((LEFT, 980), "Geser untuk membaca  →", fill=sub_c, font=header)

        blocks = [content] if kind == "cover" else content
        f = font(SERIF if kind == "cover" else SANS, size)
        heights = [block_height(b, size) for b in blocks]
        total_h = sum(heights) + post_gap(size) * (len(blocks) - 1)
        y = TOP + max(0, (BOX_H - total_h) / 2)

        for bi, block in enumerate(blocks):
            if bi:
                mid = y + post_gap(size) / 2
                draw.line([(LEFT, mid), (LEFT + 48, mid)], fill=line_c, width=3)
                y += post_gap(size)
            for pi, para in enumerate(block):
                if pi:
                    y += para_gap(size)
                for line in para:
                    draw.text((LEFT, y), line, fill=text_c, font=f)
                    y += line_h(size)

        name = f"{prefix}_{idx}.jpg"
        img.save(name, "JPEG", quality=95)
        files.append(name)
    return files
