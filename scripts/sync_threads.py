"""Sinkronisasi utas Threads terbaru -> carousel Instagram + draf WordPress.

Setiap kegagalan API dilaporkan dengan jelas dan membuat run GitHub Actions
GAGAL (merah), supaya masalah seperti token kedaluwarsa tidak tersembunyi.
"""
import base64
import io
import os
import sys
import textwrap
import time

import requests
from PIL import Image, ImageDraw, ImageFont

LAST_ID_FILE = "last_thread_id.txt"
TIMEOUT = 60

THREADS_API = "https://graph.threads.net/v1.0"
IG_API = "https://graph.instagram.com/v20.0"


def env(name, required=True):
    value = os.environ.get(name, "").strip()
    if required and not value:
        fail(f"Secret {name} kosong / belum diisi di GitHub (Settings > Secrets > Actions).")
    return value


def fail(msg):
    print(f"::error::{msg}")
    sys.exit(1)


class ApiError(RuntimeError):
    pass


def check(resp, service):
    """Ubah respons HTTP menjadi dict, atau lempar ApiError yang jelas."""
    try:
        data = resp.json()
    except ValueError:
        data = {"raw": resp.text[:500]}
    err = data.get("error") if isinstance(data, dict) else None
    if resp.status_code >= 400 or err:
        if isinstance(err, dict):
            code = err.get("code")
            sub = err.get("error_subcode")
            message = err.get("message", "")
            hint = ""
            if code == 190 or sub in (463, 467):
                hint = (
                    " -> TOKEN KEDALUWARSA/TIDAK VALID. Buat token baru di Meta for Developers "
                    "(app Thread2Blog) lalu perbarui secret di GitHub."
                )
            raise ApiError(f"{service} error {code}/{sub}: {message}{hint}")
        raise ApiError(f"{service} HTTP {resp.status_code}: {data}")
    return data


def get(url, service, **kw):
    return check(requests.get(url, timeout=TIMEOUT, **kw), service)


def post(url, service, **kw):
    return check(requests.post(url, timeout=TIMEOUT, **kw), service)


# ---------------------------------------------------------------- Threads

def fetch_thread_chain(token):
    res = get(
        f"{THREADS_API}/me/threads",
        "Threads",
        params={"fields": "id,text,timestamp,media_type,media_url,username", "access_token": token},
    )
    posts = res.get("data", [])
    if not posts:
        return None

    root = posts[0]
    chain = [root.get("text", "")]
    username = root.get("username", "")
    current_id = root.get("id", "")

    if username:
        while True:
            r = get(
                f"{THREADS_API}/{current_id}/replies",
                "Threads (replies)",
                params={"fields": "id,text,timestamp,username", "access_token": token},
            )
            replies = sorted(r.get("data", []), key=lambda x: x.get("timestamp", ""))
            nxt = next((x for x in replies if x.get("username") == username), None)
            if not nxt:
                break
            if nxt.get("text"):
                chain.append(nxt["text"])
            current_id = nxt.get("id")

    return root, chain


# ---------------------------------------------------------------- Slides

def download_fonts():
    fonts = {
        "font_serif.ttf": "https://github.com/google/fonts/raw/main/ofl/playfairdisplay/PlayfairDisplay%5Bwght%5D.ttf",
        "font_sans.ttf": "https://github.com/google/fonts/raw/main/ofl/inter/Inter%5Bopsz%2Cwght%5D.ttf",
    }
    for name, url in fonts.items():
        r = requests.get(url, timeout=TIMEOUT)
        r.raise_for_status()
        with open(name, "wb") as f:
            f.write(r.content)


def render_slide(idx, total, text, photo_url=None):
    title_font = ImageFont.truetype("font_serif.ttf", 48)
    body_font = ImageFont.truetype("font_sans.ttf", 36)
    header_font = ImageFont.truetype("font_sans.ttf", 24)

    if photo_url:
        print("Foto ditemukan di Threads pertama! Membuat sampul berfoto...")
        r = requests.get(photo_url, timeout=TIMEOUT)
        r.raise_for_status()
        raw = Image.open(io.BytesIO(r.content)).convert("RGB")
        w, h = raw.size
        m = min(w, h)
        left, top = (w - m) / 2, (h - m) / 2
        img = raw.crop((left, top, left + m, top + m)).resize((1080, 1080))
        overlay = Image.new("RGBA", (1080, 1080), (0, 0, 0, 140))
        img.paste(overlay, (0, 0), overlay)
        text_color, sub_color, line_color = "#FFFFFF", "#E0E0E0", "#888888"
    else:
        img = Image.new("RGB", (1080, 1080), color="#FAF8F5")
        text_color, sub_color, line_color = "#1A1A1A", "#555555", "#E2E0DC"
    draw = ImageDraw.Draw(img)

    draw.text((90, 80), "gussur.com — Laju Laku Lalu", fill=sub_color, font=header_font)
    draw.text((930, 80), f"{idx + 1}/{total}", fill=sub_color, font=header_font)
    draw.line([(90, 130), (990, 130)], fill=line_color, width=2)

    if idx == 0:
        font, width, spacing = title_font, 28, 12
    else:
        font, width, spacing = body_font, 38, 8

    paragraphs = [p.strip() for p in text.split("\n") if p.strip()]
    final_text = "\n\n".join("\n".join(textwrap.wrap(p, width=width)) for p in paragraphs)
    bbox = draw.multiline_textbbox((0, 0), final_text, font=font, align="left", spacing=spacing)
    y = (1080 - (bbox[3] - bbox[1])) / 2
    draw.multiline_text((90, max(y, 220)), final_text, fill=text_color, font=font, align="left", spacing=spacing)

    draw.line([(90, 950), (990, 950)], fill=line_color, width=2)
    draw.text((900, 980), "@gussur", fill=sub_color, font=header_font)

    filename = f"slide_{idx}.jpg"
    img.save(filename, "JPEG", quality=95)
    return filename


def upload_imgbb(filename, key):
    with open(filename, "rb") as f:
        res = post("https://api.imgbb.com/1/upload", "ImgBB", data={"key": key}, files={"image": f})
    data = res.get("data") or {}
    url = data.get("display_url") or data.get("url")
    if not url:
        raise ApiError(f"ImgBB tidak mengembalikan URL gambar: {res}")
    return url


# ---------------------------------------------------------------- Instagram

def publish_carousel(ig_user_id, token, image_urls, caption):
    children = []
    for i, url in enumerate(image_urls):
        res = post(
            f"{IG_API}/{ig_user_id}/media",
            f"Instagram (slide {i + 1})",
            params={"access_token": token},
            data={"image_url": url, "is_carousel_item": "true"},
        )
        children.append(res["id"])

    res = post(
        f"{IG_API}/{ig_user_id}/media",
        "Instagram (induk carousel)",
        params={"access_token": token},
        data={"media_type": "CAROUSEL", "children": ",".join(children), "caption": caption},
    )
    creation_id = res["id"]
    print(f"Induk carousel dibuat (ID: {creation_id}). Menunggu status siap publish...")

    for attempt in range(12):
        status = get(
            f"{IG_API}/{creation_id}",
            "Instagram (status)",
            params={"fields": "status_code,status", "access_token": token},
        )
        code = status.get("status_code")
        print(f"Pengecekan ke-{attempt + 1}: status = {code}")
        if code == "FINISHED":
            break
        if code == "ERROR":
            raise ApiError(f"Instagram menolak carousel: {status}")
        time.sleep(5)
    else:
        raise ApiError("Instagram belum selesai memproses gambar setelah 60 detik.")

    pub = post(
        f"{IG_API}/{ig_user_id}/media_publish",
        "Instagram (publish)",
        params={"access_token": token},
        data={"creation_id": creation_id},
    )
    print(f"Carousel IG terbit: {pub}")


# ---------------------------------------------------------------- WordPress

def send_wordpress(wp_url, user, password, root_text, chain):
    body = "".join("<p>" + t.replace("\n", "<br>") + "</p>" for t in chain if t)
    title = (root_text[:50] + "...") if len(root_text) > 50 else root_text
    content = f"{body}<br><hr><p><i>Diimpor otomatis dari Utas Threads ({len(chain)} bagian)</i></p>"
    auth = base64.b64encode(f"{user}:{password}".encode()).decode()
    res = post(
        f"{wp_url}/wp-json/wp/v2/posts",
        "WordPress",
        json={"title": f"[Threads] {title}", "content": content, "status": "draft"},
        headers={"Authorization": f"Basic {auth}"},
    )
    print(f"Draf WordPress dibuat (ID: {res.get('id')}).")


# ---------------------------------------------------------------- Main

def main():
    threads_token = env("THREADS_ACCESS_TOKEN")
    ig_user_id = env("IG_USER_ID")
    ig_token = env("IG_ACCESS_TOKEN")
    imgbb_key = env("IMGBB_API_KEY")
    wp_url = env("WP_URL").rstrip("/")
    wp_user = env("WP_USERNAME")
    wp_password = env("WP_APP_PASSWORD")

    last_id = ""
    if os.path.exists(LAST_ID_FILE):
        with open(LAST_ID_FILE) as f:
            last_id = f.read().strip()

    try:
        result = fetch_thread_chain(threads_token)
    except ApiError as e:
        fail(str(e))

    if result is None:
        print("Akun Threads tidak punya postingan.")
        return
    root, chain = result
    root_id = root.get("id", "")
    root_text = root.get("text", "")

    if root_id == last_id:
        print(f"Utas terbaru (ID: {root_id}) sudah pernah diproses. Tidak ada yang baru.")
        return

    print(f"Utas BARU ditemukan (ID: {root_id}), {len(chain)} bagian.")

    errors = []

    try:
        download_fonts()
        slides = chain[:10]
        urls = []
        for idx, text in enumerate(slides):
            photo = root.get("media_url") if idx == 0 else None
            urls.append(upload_imgbb(render_slide(idx, len(slides), text, photo), imgbb_key))
        publish_carousel(ig_user_id, ig_token, urls, f"{root_text}\n\n---\nUtas lengkap di gussur.com")
    except (ApiError, requests.RequestException, OSError) as e:
        errors.append(f"Instagram gagal: {e}")

    try:
        send_wordpress(wp_url, wp_user, wp_password, root_text, chain)
    except (ApiError, requests.RequestException) as e:
        errors.append(f"WordPress gagal: {e}")

    # Tandai utas sudah diproses walau sebagian gagal, supaya tidak terjadi
    # posting ganda tiap jam. Kegagalan tetap muncul sebagai run merah.
    with open(LAST_ID_FILE, "w") as f:
        f.write(root_id)

    if errors:
        for e in errors:
            print(f"::error::{e}")
        sys.exit(1)
    print("Selesai: IG dan WordPress berhasil.")


if __name__ == "__main__":
    main()
