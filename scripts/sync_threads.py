"""Sinkronisasi utas Threads terbaru -> carousel Instagram + draf WordPress.

Setiap kegagalan API dilaporkan dengan jelas dan membuat run GitHub Actions
GAGAL (merah), supaya masalah seperti token kedaluwarsa tidak tersembunyi.
"""
import base64
import os
import subprocess
import sys
import time

import requests

import slides
import sync_state
from artikel.http import TIMEOUT, ApiError, get, post

LAST_ID_FILE = "last_thread_id.txt"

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


# ---------------------------------------------------------------- Instagram

def publish_carousel(ig_user_id, token, image_urls, caption):
    if len(image_urls) == 1:
        # Instagram mewajibkan carousel minimal 2 gambar: terbitkan sebagai foto tunggal.
        res = post(
            f"{IG_API}/{ig_user_id}/media",
            "Instagram (foto tunggal)",
            params={"access_token": token},
            data={"image_url": image_urls[0], "caption": caption},
        )
        creation_id = res["id"]
        print(f"Postingan foto tunggal dibuat (ID: {creation_id}). Menunggu status siap publish...")
    else:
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
    wp_url = env("WP_URL").rstrip("/")
    wp_user = env("WP_USERNAME")
    wp_password = env("WP_APP_PASSWORD")

    legacy_last_id = ""
    if os.path.exists(LAST_ID_FILE):
        with open(LAST_ID_FILE) as f:
            legacy_last_id = f.read().strip()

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

    state, tasks = sync_state.plan(sync_state.load(), root_id, legacy_last_id)
    if not tasks:
        print(f"Utas terbaru (ID: {root_id}) sudah diproses "
              f"(berhasil: {', '.join(state.get('done', [])) or '-'}). Tidak ada yang baru.")
        sync_state.save(state)
        return

    print(f"Utas {root_id}, {len(chain)} bagian. Dikerjakan: {', '.join(tasks)} "
          f"(percobaan ke-{state.get('attempts', 0) + 1} dari {sync_state.MAX_ATTEMPTS}).")

    results, errors = {}, []

    if "ig" in tasks:
        try:
            download_fonts()
            plan = slides.plan_carousel(chain)
            print(f"{len(chain)} bagian utas dimuat ke {len(plan)} slide.")
            files = slides.render(plan, photo_url=root.get("media_url"))
            urls = sync_state.host_images(files, root_id, state)
            publish_carousel(ig_user_id, ig_token, urls, f"{root_text}\n\n---\nUtas lengkap di gussur.com")
            results["ig"] = True
        except (ApiError, requests.RequestException, OSError, RuntimeError,
                subprocess.CalledProcessError) as e:
            errors.append(f"Instagram gagal: {e}")

    if "wp" in tasks:
        try:
            send_wordpress(wp_url, wp_user, wp_password, root_text, chain)
            results["wp"] = True
        except (ApiError, requests.RequestException) as e:
            errors.append(f"WordPress gagal: {e}")

    # Catat hasil per bagian: yang berhasil tidak diulang, yang gagal dicoba lagi
    # di run berikutnya sampai batas percobaan.
    state = sync_state.record(state, results)
    sync_state.save(state)
    with open(LAST_ID_FILE, "w") as f:
        f.write(root_id)

    if errors:
        left = sync_state.MAX_ATTEMPTS - state["attempts"]
        for e in errors:
            print(f"::error::{e}")
        print(f"Akan dicoba lagi pada run berikutnya ({left} percobaan tersisa)." if left > 0
              else "Batas percobaan habis; utas ini tidak dicoba lagi.")
        sys.exit(1)
    print("Selesai: IG dan WordPress berhasil.")


if __name__ == "__main__":
    main()
