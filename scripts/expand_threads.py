"""Kembangkan draf utas berstatus Tertunda di WordPress menjadi artikel (tetap draf).

Repo ini publik: log hanya memuat ID pos dan hasilnya. Alasan lengkap ditulis di draf.
"""
import os
import sys

import requests

from artikel import gemini, render, thread_post, thread_writer, wordpress
from artikel.http import ApiError

MAX_PER_RUN = 2
FALLBACK_TITLE = "Artikel dari utas (judul belum ada)"
ERRORS = (ApiError, KeyError, requests.RequestException)


def _env(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise ApiError(f"Secret {name} kosong / belum diisi di GitHub (Settings > Secrets > Actions).")
    return value


def _save_if_unchanged(wp, post, **fields):
    """Simpan hanya bila Agus belum menyunting atau mengubah status pos sejak dibaca."""
    now = wordpress.get_post(*wp, post["id"])
    if now["modified"] != post["modified"] or now["status"] != "pending":
        print(f"::warning::Pos {post['id']} berubah saat diproses; hasil tidak ditimpakan.")
        return False
    wordpress.save_draft(*wp, post["id"], **fields)
    return True


def _expand(key, model, wp, post):
    """Proses satu pos. True bila tidak ada kegagalan."""
    note, thread = thread_post.parse(post["raw"])
    try:
        if not thread:
            raise thread_writer.BahanKurang("Isi utas kosong.")
        article, angle, sources, issues = thread_writer.produce(key, model, thread, note)
        titles = [render.plain(t) for t in article.get("titles") or [FALLBACK_TITLE]]
        meta = render.plain(article.get("meta_description") or "")
        content = (render.marker_warning(article["markdown"])
                   + render.thread_note_box(angle, sources, titles, meta, issues, thread,
                                          note, thread_post.images(post["raw"]))
                   + render.to_html(article["markdown"]))
    except Exception as e:  # jawaban AI tak terduga pun harus mengembalikan draf, bukan menggantungnya
        lacking = isinstance(e, thread_writer.BahanKurang)
        reason = str(e) if isinstance(e, ApiError) else f"gangguan jaringan atau jawaban Gemini ({type(e).__name__})"
        _save_if_unchanged(wp, post, content=thread_post.with_failure(post["raw"], reason))
        level, what = ("warning", "bahan belum cukup") if lacking else ("error", f"gagal ({type(e).__name__})")
        print(f"::{level}::Pos {post['id']}: {what}. Alasan ditulis di atas drafnya.")
        return lacking

    if _save_if_unchanged(wp, post, title=titles[0], content=content, excerpt=meta):
        print(f"Pos {post['id']}: artikel disimpan sebagai draf ({len(issues)} catatan mutu).")
    return True


def main():
    try:
        key = _env("VERTEX_API_KEY")
        wp = (_env("WP_URL"), _env("WP_USERNAME"), _env("WP_APP_PASSWORD"))
        posts = wordpress.pending_threads(*wp)
        if not posts:
            print("Tidak ada utas berstatus Tertunda.")
            return
        model = gemini.model_name(os.environ.get("VERTEX_MODEL", "").strip())
    except ERRORS as e:
        print(f"::error::{e}")
        sys.exit(1)

    print(f"{len(posts)} utas Tertunda; diproses paling banyak {MAX_PER_RUN}. Model: {model}")
    ok = True
    for post in posts[:MAX_PER_RUN]:
        try:
            ok = _expand(key, model, wp, post) and ok
        except Exception as e:  # WordPress tidak bisa dibaca/disimpan: pos tetap Tertunda
            print(f"::error::Pos {post['id']}: WordPress gagal ({type(e).__name__}); dicoba lagi run berikutnya.")
            ok = False
    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
