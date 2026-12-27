import pytest

from artikel import http
from artikel.http import ApiError, check


def test_check_returns_dict_on_200(fake_response):
    assert check(fake_response(200, {"id": "1"}), "X") == {"id": "1"}


def test_check_raises_with_token_hint_on_190(fake_response):
    resp = fake_response(400, {"error": {"code": 190, "message": "Session has expired"}})
    with pytest.raises(ApiError, match="TOKEN KEDALUWARSA"):
        check(resp, "Threads")


def test_check_raises_checkpoint_hint(fake_response):
    resp = fake_response(400, {"error": {"code": 190, "message": "account needs to complete a checkpoint"}})
    with pytest.raises(ApiError, match="CHECKPOINT"):
        check(resp, "Threads")


def test_check_handles_non_json_body(fake_response):
    with pytest.raises(ApiError, match="HTTP 502"):
        check(fake_response(502, None, text="Bad gateway"), "WordPress")


def unreachable():
    from urllib3.exceptions import MaxRetryError, NewConnectionError
    return http.requests.ConnectionError(MaxRetryError(None, "/", NewConnectionError(None, "Network is unreachable")))


def flaky(monkeypatch, name, errors, result):
    calls, waits = [], []

    def send(url, **k):
        calls.append(url)
        if errors:
            raise errors.pop(0)
        return result

    monkeypatch.setattr(http.requests, name, send)
    monkeypatch.setattr(http.time, "sleep", waits.append)
    return calls, waits


@pytest.mark.parametrize("name", ["get", "post"])
def test_retries_when_connection_never_opened(monkeypatch, fake_response, name):
    errors = [unreachable(), http.requests.ConnectTimeout("lambat")]
    calls, waits = flaky(monkeypatch, name, errors, fake_response(200, {"id": 1}))
    assert getattr(http, name)("https://x", "X") == {"id": 1}
    assert len(calls) == 3 and waits == list(http.CONNECT_WAITS)


def test_gives_up_after_last_wait(monkeypatch):
    calls, _ = flaky(monkeypatch, "get", [unreachable() for _ in range(9)], None)
    with pytest.raises(http.requests.ConnectionError):
        http.get("https://x", "X")
    assert len(calls) == len(http.CONNECT_WAITS) + 1


@pytest.mark.parametrize("error", ["ConnectionError", "ReadTimeout"])
def test_never_resends_when_server_may_have_received_it(monkeypatch, error):
    calls, waits = flaky(monkeypatch, "post", [getattr(http.requests, error)("putus")], None)
    with pytest.raises(http.requests.RequestException):
        http.post("https://x", "X")
    assert len(calls) == 1 and waits == []


def test_wordpress_calls_survive_a_failed_connection(monkeypatch, fake_response):
    from artikel import wordpress
    flaky(monkeypatch, "get", [unreachable()], fake_response(200, []))
    assert wordpress.pending_threads("https://x", "u", "p") == []
    flaky(monkeypatch, "get", [unreachable()], fake_response(200, []))
    assert wordpress.existing_titles("https://x", "u", "p") == []
    flaky(monkeypatch, "post", [unreachable()], fake_response(201, {"id": 5}))
    assert wordpress.create_draft("https://x", "u", "p", "J", "i", "r") == 5
    flaky(monkeypatch, "post", [unreachable()], fake_response(200, {"id": 5}))
    wordpress.save_draft("https://x", "u", "p", 5, title="J")
