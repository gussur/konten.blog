"""Riset -> tulis -> periksa mutu -> (maks. satu) revisi."""
from urllib.parse import urlparse

from artikel import gemini, prompts, quality
from artikel.http import ApiError

MIN_SITES = 3  # rancangan: 3-5 sumber nyata


def _site(source):
    host = urlparse(source.get("uri", "")).netloc
    if not host or "vertexaisearch" in host:  # tautan pengalihan belum terurai: pakai judul (domain)
        host = source.get("title", "")
    return host.lower().removeprefix("www.")


def research_prompted(api_key, model, prompt, suffix=""):
    sites = set()
    for _ in range(2):  # Gemini kadang menjawab tanpa mencari: coba sekali lagi
        notes, sources = gemini.research(api_key, model, prompt)
        sites = {_site(s) for s in sources}
        if len(sites) >= MIN_SITES:
            return notes, sources
    raise ApiError(f"Riset kurang sumber ({len(sites)} situs, minimal {MIN_SITES}){suffix}")


def research_idea(api_key, model, idea):
    return research_prompted(api_key, model, prompts.research_prompt(idea), f" untuk ide: {idea['title']}")


def write_article(api_key, model, idea, notes, sources):
    return gemini.generate_json(api_key, model, prompts.writing_prompt(idea, notes, sources))


def revise_article(api_key, model, article, issues):
    return gemini.generate_json(api_key, model, prompts.revision_prompt(article, issues), temperature=0.4)


def produce(api_key, model, idea):
    notes, sources = research_idea(api_key, model, idea)
    article = write_article(api_key, model, idea, notes, sources)
    issues = quality.check_draft(article.get("markdown", ""))
    if issues:
        print("Draf pertama perlu revisi: " + " | ".join(issues))
        try:
            revised = revise_article(api_key, model, article, issues)
            if not revised.get("markdown"):
                raise ApiError("hasil revisi tanpa isi artikel")
            article = revised
            issues = quality.check_draft(article["markdown"])
        except ApiError as e:
            issues = issues + [f"Revisi otomatis gagal ({e}); ini draf pertama."]
    return article, sources, issues
