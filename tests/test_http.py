import pytest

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
