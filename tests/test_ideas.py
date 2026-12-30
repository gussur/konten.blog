import pytest
import requests

from artikel import ideas
from artikel.http import ApiError


def test_threads_top_posts_ranks_by_engagement(monkeypatch, fake_response):
    def get(url, params=None, **k):
        if url.endswith("/me/threads"):
            return fake_response(200, {"data": [{"id": "1", "text": "Sepi"}, {"id": "2", "text": "Ramai " * 100}]})
        likes = {"1": 1, "2": 40}[url.split("/")[-2]]
        return fake_response(200, {"data": [
            {"name": "likes", "values": [{"value": likes}]},
            {"name": "replies", "values": [{"value": 2}]},
        ]})

    monkeypatch.setattr(ideas.requests, "get", get)
    top = ideas.threads_top_posts("t", top=1)
    assert len(top) == 1
    assert top[0]["source"] == "threads"
    assert top[0]["score"] == 42
    assert len(top[0]["text"]) <= 300


def test_search_suggestions_dedupes(monkeypatch, fake_response):
    monkeypatch.setattr(ideas.requests, "get", lambda url, params=None, **k: fake_response(200, [params["q"], ["sepeda touring murah", "sepeda touring murah"]]))
    out = ideas.search_suggestions(["sepeda touring"])
    assert [o["text"] for o in out] == ["sepeda touring murah"]
    assert out[0]["source"] == "google"


def test_collect_warns_and_continues_when_threads_fails(monkeypatch, capsys):
    def boom(*a, **k):
        raise ApiError("Threads error 10: izin insights")

    monkeypatch.setattr(ideas, "threads_top_posts", boom)
    monkeypatch.setattr(ideas, "search_suggestions", lambda p: [{"source": "google", "text": "tips lari pagi"}])
    out = ideas.collect_candidates("t")
    assert out == [{"source": "google", "text": "tips lari pagi"}]
    assert "::warning::" in capsys.readouterr().out


def test_collect_raises_when_all_sources_empty(monkeypatch):
    monkeypatch.setattr(ideas, "threads_top_posts", lambda t: [])

    def blocked(p):
        raise requests.ConnectionError("blocked")

    monkeypatch.setattr(ideas, "search_suggestions", blocked)
    with pytest.raises(ApiError, match="Tidak ada calon ide"):
        ideas.collect_candidates("t")


def test_search_suggestions_keeps_partial_results_when_one_query_blocked(monkeypatch, fake_response, capsys):
    def get(url, params=None, **k):
        if params["q"].endswith("tips"):
            return fake_response(429, None, text="Too Many Requests")
        return fake_response(200, [params["q"], [params["q"] + " pemula"]])

    monkeypatch.setattr(ideas.requests, "get", get)
    out = ideas.search_suggestions(["lari"])
    assert [o["text"] for o in out] == ["lari pemula", "lari cara pemula"]
    assert "::warning::" in capsys.readouterr().out


def test_threads_posts_kept_unranked_when_insights_denied(monkeypatch, fake_response, capsys):
    def get(url, params=None, **k):
        if url.endswith("/me/threads"):
            return fake_response(200, {"data": [{"id": "1", "text": "Satu"}, {"id": "2", "text": "Dua"}]})
        return fake_response(400, {"error": {"code": 10, "message": "izin insights"}})

    monkeypatch.setattr(ideas.requests, "get", get)
    top = ideas.threads_top_posts("t", top=5)
    assert [p["text"] for p in top] == ["Satu", "Dua"]
    assert "insights" in capsys.readouterr().out


def test_search_suggestions_capped(monkeypatch, fake_response):
    monkeypatch.setattr(ideas.requests, "get",
                        lambda url, params=None, **k: fake_response(200, [params["q"], [params["q"] + str(i) for i in range(10)]]))
    assert len(ideas.search_suggestions(["lari", "sepeda"], limit=12)) == 12
