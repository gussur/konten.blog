import pytest

from artikel import gemini
from artikel.http import ApiError

def text_reply(fake_response, text, grounding=None):
    cand = {"content": {"parts": [{"text": text}]}}
    if grounding is not None:
        cand["groundingMetadata"] = grounding
    return fake_response(200, {"candidates": [cand]})


def test_model_name_default_and_override():
    assert gemini.model_name("") == "gemini-3.5-flash"
    assert gemini.model_name("gemini-x") == "gemini-x"


def test_calls_vertex_with_key_in_header(monkeypatch, fake_response):
    sent = {}

    def post(url, headers=None, **k):
        sent.update(url=url, headers=headers)
        return text_reply(fake_response, "{}")

    monkeypatch.setattr(gemini.requests, "post", post)
    gemini.generate_json("RAHASIA", "gemini-x", "p")
    assert sent["url"] == "https://aiplatform.googleapis.com/v1/publishers/google/models/gemini-x:generateContent"
    assert sent["headers"]["x-goog-api-key"] == "RAHASIA"


def test_generate_json_parses_object(monkeypatch, fake_response):
    monkeypatch.setattr(gemini.requests, "post", lambda *a, **k: text_reply(fake_response, '{"a": 1}'))
    assert gemini.generate_json("k", "m", "p") == {"a": 1}


def test_generate_json_retries_once_then_raises(monkeypatch, fake_response):
    calls = []

    def post(*a, **k):
        calls.append(1)
        return text_reply(fake_response, '{"a": ')

    monkeypatch.setattr(gemini.requests, "post", post)
    with pytest.raises(ApiError, match="JSON tidak valid"):
        gemini.generate_json("k", "m", "p")
    assert len(calls) == 2


def test_research_returns_unique_sources(monkeypatch, fake_response):
    grounding = {"groundingChunks": [
        {"web": {"uri": "https://a", "title": "A"}},
        {"web": {"uri": "https://a", "title": "A"}},
        {"web": {"uri": "https://b", "title": "B"}},
    ]}
    sent = {}

    def post(url, json=None, **k):
        sent.update(json)
        return text_reply(fake_response, "catatan", grounding)

    monkeypatch.setattr(gemini.requests, "post", post)
    text, sources = gemini.research("k", "m", "p")
    assert text == "catatan"
    assert sources == [{"title": "A", "uri": "https://a"}, {"title": "B", "uri": "https://b"}]
    assert sent["tools"] == [{"googleSearch": {}}]


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    waits = []
    monkeypatch.setattr(gemini.time, "sleep", waits.append)
    return waits


def test_call_recovers_from_temporary_429(monkeypatch, fake_response, no_sleep):
    busy = fake_response(429, {"error": {"code": 429, "message": "busy"}})
    replies = [busy, busy, text_reply(fake_response, '{"ok": true}')]
    monkeypatch.setattr(gemini.requests, "post", lambda *a, **k: replies.pop(0))
    assert gemini.generate_json("k", "m", "p") == {"ok": True}
    assert no_sleep == [20, 40]


def test_call_does_not_retry_bad_request(monkeypatch, fake_response, no_sleep):
    monkeypatch.setattr(gemini.requests, "post",
                        lambda *a, **k: fake_response(403, {"error": {"code": 403, "message": "key"}}))
    with pytest.raises(ApiError):
        gemini.generate_json("k", "m", "p")
    assert no_sleep == []


def test_429_message(monkeypatch, fake_response):
    monkeypatch.setattr(gemini.requests, "post", lambda *a, **k: fake_response(429, {"error": {"code": 429, "message": "quota"}}))
    with pytest.raises(ApiError, match="kuota Vertex habis"):
        gemini.generate_json("k", "m", "p")


def test_call_retries_once_on_503(monkeypatch, fake_response):
    replies = [fake_response(503, {"error": {"code": 503, "message": "overloaded"}}), text_reply(fake_response, '{"ok": true}')]
    monkeypatch.setattr(gemini.requests, "post", lambda *a, **k: replies.pop(0))
    assert gemini.generate_json("k", "m", "p") == {"ok": True}


def test_research_resolves_redirect_urls(monkeypatch, fake_response):
    grounding = {"groundingChunks": [{"web": {"uri": "https://vertexaisearch.cloud.google.com/grounding-api-redirect/abc", "title": "kompas.com"}}]}
    monkeypatch.setattr(gemini.requests, "post", lambda *a, **k: text_reply(fake_response, "c", grounding))

    class Head:
        status_code = 302
        headers = {"Location": "https://www.kompas.com/artikel-asli"}

    monkeypatch.setattr(gemini.requests, "head", lambda *a, **k: Head())
    _, sources = gemini.research("k", "m", "p")
    assert sources == [{"title": "kompas.com", "uri": "https://www.kompas.com/artikel-asli"}]


def test_429_message_includes_quota_details(monkeypatch, fake_response):
    body = {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED",
                      "message": "Quota exceeded for metric: generate_content_free_tier_search_grounding, limit: 0",
                      "details": [{"@type": "type.googleapis.com/google.rpc.QuotaFailure",
                                   "violations": [{"quotaMetric": "generativelanguage.googleapis.com/search_grounding_requests",
                                                   "quotaId": "SearchGroundingRequestsPerDayPerProject"}]}]}}
    monkeypatch.setattr(gemini.requests, "post", lambda *a, **k: fake_response(429, body))
    with pytest.raises(ApiError) as e:
        gemini.research("k", "m", "p")
    msg = str(e.value)
    assert "kuota Vertex habis" in msg
    assert "search_grounding" in msg
    assert "SearchGroundingRequestsPerDayPerProject" in msg
