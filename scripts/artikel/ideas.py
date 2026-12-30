"""Kumpulkan calon ide artikel: utas Threads terpopuler + saran pencarian Google."""
from itertools import zip_longest

import requests

from artikel.http import TIMEOUT, ApiError, get

THREADS_API = "https://graph.threads.net/v1.0"
SUGGEST_URL = "https://suggestqueries.google.com/complete/search"

PILLARS = [
    "lari",
    "sepeda touring",
    "bikepacking",
    "merakit sepeda",
    "perjalanan murah",
    "naik gunung",
    "jalan kaki keliling kota",
]


def threads_top_posts(token, limit=50, top=8):
    posts = get(
        f"{THREADS_API}/me/threads",
        "Threads",
        params={"fields": "id,text", "limit": limit, "access_token": token},
    ).get("data", [])
    ranked, denied = [], None
    for p in posts:
        if not p.get("text"):
            continue
        item = {"source": "threads", "text": p["text"][:300]}
        if denied is None:
            try:
                res = get(
                    f"{THREADS_API}/{p['id']}/insights",
                    "Threads (insights)",
                    params={"metric": "likes,replies,reposts,quotes", "access_token": token},
                )
                item["score"] = sum(v.get("value", 0) for m in res.get("data", []) for v in m.get("values", []))
            except ApiError as e:  # tanpa izin insights, teks utas tetap berguna sebagai ide
                denied = e
        ranked.append(item)
    if denied:
        print(f"::warning::Insights Threads gagal ({denied}); utas terbaru dipakai tanpa peringkat.")
        ranked = [{"source": "threads", "text": r["text"]} for r in ranked]
    else:
        ranked.sort(key=lambda x: x["score"], reverse=True)
    return ranked[:top]


def search_suggestions(pillars, limit=20):
    """Saran pencarian Google, paling banyak `limit`, dibagi rata antar pilar."""
    seen, per_pillar, failed = set(), [], []
    for pillar in pillars:
        out = []
        per_pillar.append(out)
        for q in (pillar, f"{pillar} cara", f"{pillar} tips"):
            try:
                r = requests.get(SUGGEST_URL, params={"client": "firefox", "hl": "id", "q": q}, timeout=TIMEOUT)
                r.raise_for_status()
                data = r.json()
            except (requests.RequestException, ValueError):
                failed.append(q)
                continue
            for s in data[1] if len(data) > 1 else []:
                if s not in seen:
                    seen.add(s)
                    out.append({"source": "google", "text": s})
    if failed:
        print(f"::warning::{len(failed)} permintaan saran Google gagal (mis. '{failed[0]}'); hasil lain tetap dipakai.")
    mixed = [s for rank in zip_longest(*per_pillar) for s in rank if s]
    return mixed[:limit]


def collect_candidates(threads_token):
    out = []
    for name, fn in (
        ("Threads", lambda: threads_top_posts(threads_token)),
        ("saran pencarian Google", lambda: search_suggestions(PILLARS)),
    ):
        try:
            out += fn()
        except (ApiError, requests.RequestException, ValueError) as e:
            print(f"::warning::Sumber ide {name} gagal, dilewati: {e}")
    if not out:
        raise ApiError("Tidak ada calon ide dari sumber mana pun (Threads dan saran Google kosong/gagal).")
    return out
