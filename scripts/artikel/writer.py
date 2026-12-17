"""Riset -> tulis -> periksa mutu -> (maks. satu) revisi."""
from artikel import gemini, prompts, quality
from artikel.http import ApiError

MIN_SOURCES = 2


def research_idea(api_key, model, idea):
    notes, sources = gemini.research(api_key, model, prompts.research_prompt(idea))
    if len(sources) < MIN_SOURCES:
        raise ApiError(f"Riset kurang sumber ({len(sources)} sumber) untuk ide: {idea['title']}")
    return notes, sources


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
        article = revise_article(api_key, model, article, issues)
        issues = quality.check_draft(article.get("markdown", ""))
    return article, sources, issues
