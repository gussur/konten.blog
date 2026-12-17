import pytest

from artikel import writer
from artikel.http import ApiError

IDEA = {"title": "Bawaan bikepacking 3 hari", "angle": "", "keyword": ""}


def test_research_idea_requires_two_sources(monkeypatch):
    monkeypatch.setattr(writer.gemini, "research", lambda *a: ("catatan", [{"title": "A", "uri": "https://a"}]))
    with pytest.raises(ApiError, match="Riset kurang sumber"):
        writer.research_idea("k", "m", IDEA)


def test_produce_revises_once_then_returns_remaining_issues(monkeypatch):
    srcs = [{"title": "A", "uri": "https://a"}, {"title": "B", "uri": "https://b"}]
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
    srcs = [{"title": "A", "uri": "https://a"}, {"title": "B", "uri": "https://b"}]
    monkeypatch.setattr(writer.gemini, "research", lambda *a: ("catatan", srcs))
    monkeypatch.setattr(writer.quality, "check_draft", lambda md: [])
    calls = []
    monkeypatch.setattr(writer.gemini, "generate_json", lambda *a, **k: calls.append(1) or {"titles": ["a"], "meta_description": "m", "markdown": "x"})
    _, _, issues = writer.produce("k", "m", IDEA)
    assert issues == [] and len(calls) == 1
