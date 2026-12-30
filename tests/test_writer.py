import pytest

from artikel import writer
from artikel.http import ApiError

IDEA = {"title": "Bawaan bikepacking 3 hari", "angle": "", "keyword": ""}


def test_research_idea_requires_three_sources(monkeypatch):
    monkeypatch.setattr(writer.gemini, "research", lambda *a: ("catatan", [{"title": "A", "uri": "https://a"}]))
    with pytest.raises(ApiError, match="Riset kurang sumber"):
        writer.research_idea("k", "m", IDEA)


def test_produce_revises_once_then_returns_remaining_issues(monkeypatch):
    srcs = [{"title": "A", "uri": "https://a"}, {"title": "B", "uri": "https://b"}, {"title": "C", "uri": "https://c"}]
    monkeypatch.setattr(writer.gemini, "research", lambda *a: ("catatan", srcs))
    prompts_sent = []

    def gen(api_key, model, prompt, temperature=0.7):
        prompts_sent.append(prompt)
        return {"titles": ["a", "b", "c"], "meta_description": "m", "markdown": "pendek"}

    monkeypatch.setattr(writer.gemini, "generate_json", gen)
    article, sources, issues = writer.produce("k", "m", IDEA)
    assert len(prompts_sent) == 2  # tulis + satu revisi
    assert sources == srcs
    assert issues  # masalah mutu tersisa dilaporkan
    assert article["markdown"] == "pendek"


def test_produce_skips_revision_when_clean(monkeypatch):
    srcs = [{"title": "A", "uri": "https://a"}, {"title": "B", "uri": "https://b"}, {"title": "C", "uri": "https://c"}]
    monkeypatch.setattr(writer.gemini, "research", lambda *a: ("catatan", srcs))
    monkeypatch.setattr(writer.quality, "check_draft", lambda md: [])
    calls = []
    monkeypatch.setattr(writer.gemini, "generate_json", lambda *a, **k: calls.append(1) or {"titles": ["a"], "meta_description": "m", "markdown": "x"})
    _, _, issues = writer.produce("k", "m", IDEA)
    assert issues == [] and len(calls) == 1


def src(domain, path="x"):
    return {"title": domain, "uri": f"https://{domain}/{path}"}


def test_research_counts_distinct_sites_not_links(monkeypatch):
    calls = []
    monkeypatch.setattr(writer.gemini, "research", lambda *a: calls.append(1) or ("c", [src("a.com", "1"), src("a.com", "2"), src("b.com")]))
    with pytest.raises(ApiError, match="2 situs"):
        writer.research_idea("k", "m", IDEA)
    assert len(calls) == 2  # dicoba ulang sekali


def test_research_retry_succeeds(monkeypatch):
    replies = [("c", []), ("c", [src("a.com"), src("b.com"), src("c.com")])]
    monkeypatch.setattr(writer.gemini, "research", lambda *a: replies.pop(0))
    notes, sources = writer.research_idea("k", "m", IDEA)
    assert len(sources) == 3


def test_produce_keeps_first_draft_when_revision_fails(monkeypatch):
    monkeypatch.setattr(writer, "research_idea", lambda *a: ("c", [src("a.com")]))
    first = {"titles": ["a"], "meta_description": "m", "markdown": "pendek"}
    monkeypatch.setattr(writer, "write_article", lambda *a: first)

    def bad_revision(*a):
        raise ApiError("Gemini mengembalikan JSON tidak valid")

    monkeypatch.setattr(writer, "revise_article", bad_revision)
    article, _, issues = writer.produce("k", "m", IDEA)
    assert article is first
    assert any("Revisi otomatis gagal" in i for i in issues)


def test_research_prompted_error_has_no_idea_title(monkeypatch):
    monkeypatch.setattr(writer.gemini, "research", lambda *a: ("c", []))
    with pytest.raises(ApiError, match=r"minimal 3\)$"):
        writer.research_prompted("k", "m", "prompt")


def test_title_rules_in_every_article_prompt():
    from artikel import prompts, thread_prompts
    import inspect
    idea = {"title": "t", "angle": "a", "keyword": "k"}
    assert prompts.TITLE_RULES in prompts.writing_prompt(idea, "n", [])
    assert prompts.TITLE_RULES in prompts.revision_prompt({"markdown": "x"}, ["masalah"])
    assert inspect.getsource(thread_prompts).count("{TITLE_RULES}") == 2
