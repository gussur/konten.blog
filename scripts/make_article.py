"""Buat satu draf artikel gussur.com: ide -> nilai -> riset -> tulis -> draf WordPress.

Setiap kegagalan inti membuat run GitHub Actions merah dengan pesan yang jelas.
"""
import os
import sys

import requests

from artikel import gemini, ideas, prompts, render, select, wordpress, writer
from artikel.http import ApiError


def _env(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise ApiError(f"Secret {name} kosong / belum diisi di GitHub (Settings > Secrets > Actions).")
    return value


def main():
    try:
        key = _env("VERTEX_API_KEY")
        wp = (_env("WP_URL"), _env("WP_USERNAME"), _env("WP_APP_PASSWORD"))
        threads_token = _env("THREADS_ACCESS_TOKEN")

        model = gemini.model_name(os.environ.get("VERTEX_MODEL", "").strip())
        print(f"Model Gemini: {model}")

        titles = wordpress.existing_titles(*wp)
        print(f"{len(titles)} judul artikel lama dibaca.")
        candidates = ideas.collect_candidates(threads_token)
        print(f"{len(candidates)} calon ide terkumpul.")

        scored = gemini.generate_json(key, model, prompts.scoring_prompt(candidates, titles), temperature=0.4)
        idea, others = select.choose_idea(select.ideas_from(scored), titles)
        print(f"Ide terpilih: {idea['title']}")

        article, sources, issues = writer.produce(key, model, idea)
        article_titles = [render.plain(t) for t in article.get("titles") or [idea["title"]]]
        meta = render.plain(article.get("meta_description") or "")
        html = render.marker_warning(article["markdown"]) + render.note_box(idea, others, sources, article_titles, meta, issues) + render.to_html(article["markdown"])
        post_id = wordpress.create_draft(*wp, article_titles[0], html, meta)
    except (ApiError, KeyError, requests.RequestException) as e:
        print(f"::error::{e}")
        sys.exit(1)

    print(f"Draf dibuat (ID: {post_id}): {article_titles[0]}")
    if issues:
        print("::warning::Draf disimpan, tapi masih ada masalah mutu: " + " | ".join(issues))


if __name__ == "__main__":
    main()
