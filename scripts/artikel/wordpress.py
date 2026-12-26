"""WordPress REST: ambil judul pos yang sudah ada, simpan draf baru."""
import base64
import html
import re

import requests

from artikel import thread_post
from artikel.http import TIMEOUT, check


def _auth(user, password):
    token = base64.b64encode(f"{user}:{password}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


def existing_titles(wp_url, user, password):
    base = wp_url.rstrip("/")
    titles, page = [], 1
    while True:
        resp = requests.get(
            f"{base}/wp-json/wp/v2/posts",
            params={"status": "publish,draft", "per_page": 100, "page": page, "_fields": "title"},
            headers=_auth(user, password),
            timeout=TIMEOUT,
        )
        if resp.status_code == 400 and page > 1:  # melewati halaman terakhir
            break
        items = check(resp, "WordPress (judul lama)") if resp.status_code >= 400 else resp.json()
        if not items:
            break
        for it in items:
            raw = it.get("title", {}).get("rendered", "")
            titles.append(html.unescape(re.sub(r"<[^>]+>", "", raw)).strip())
        page += 1
    return titles


def create_draft(wp_url, user, password, title, html_content, excerpt):
    resp = requests.post(
        f"{wp_url.rstrip('/')}/wp-json/wp/v2/posts",
        json={"title": title, "content": html_content, "excerpt": excerpt, "status": "draft"},
        headers=_auth(user, password),
        timeout=TIMEOUT,
    )
    return check(resp, "WordPress (simpan draf)")["id"]


def _editable(item):
    return {"id": item["id"], "title": html.unescape(item["title"]["raw"]), "raw": item["content"]["raw"],
            "modified": item["modified_gmt"], "status": item["status"]}


def pending_threads(wp_url, user, password):
    """Pos berstatus Tertunda (pending) hasil impor Threads, terlama lebih dulu."""
    resp = requests.get(
        f"{wp_url.rstrip('/')}/wp-json/wp/v2/posts",
        params={"status": "pending", "context": "edit", "per_page": 100, "orderby": "date", "order": "asc"},
        headers=_auth(user, password),
        timeout=TIMEOUT,
    )
    posts = [_editable(i) for i in check(resp, "WordPress (draf Tertunda)")]
    return [p for p in posts if thread_post.is_thread_import(p["title"], p["raw"])]


def get_post(wp_url, user, password, post_id):
    resp = requests.get(
        f"{wp_url.rstrip('/')}/wp-json/wp/v2/posts/{post_id}",
        params={"context": "edit"},
        headers=_auth(user, password),
        timeout=TIMEOUT,
    )
    return _editable(check(resp, "WordPress (baca draf)"))


def save_draft(wp_url, user, password, post_id, **fields):
    """Perbarui pos; statusnya selalu draft."""
    resp = requests.post(
        f"{wp_url.rstrip('/')}/wp-json/wp/v2/posts/{post_id}",
        json={**fields, "status": "draft"},
        headers=_auth(user, password),
        timeout=TIMEOUT,
    )
    check(resp, "WordPress (simpan draf)")
