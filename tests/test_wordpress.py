from artikel import wordpress


def test_existing_titles_paginates_and_unescapes(monkeypatch, fake_response):
    pages = {
        1: fake_response(200, [{"title": {"rendered": "Merakit Sepeda Turing &#8211; Bagian 1"}}]),
        2: fake_response(200, [{"title": {"rendered": "<b>Lari</b> Pagi"}}]),
        3: fake_response(400, {"code": "rest_post_invalid_page_number"}),
    }
    monkeypatch.setattr(wordpress.requests, "get", lambda url, params=None, **k: pages[params["page"]])
    assert wordpress.existing_titles("https://x", "u", "p") == ["Merakit Sepeda Turing – Bagian 1", "Lari Pagi"]


def test_create_draft_always_draft(monkeypatch, fake_response):
    sent = {}

    def post(url, json=None, headers=None, **k):
        sent.update(json=json, url=url, auth=headers["Authorization"])
        return fake_response(201, {"id": 77})

    monkeypatch.setattr(wordpress.requests, "post", post)
    assert wordpress.create_draft("https://x/", "u", "p", "Judul", "<p>isi</p>", "ringkas") == 77
    assert sent["json"]["status"] == "draft"
    assert sent["json"]["excerpt"] == "ringkas"
    assert sent["url"] == "https://x/wp-json/wp/v2/posts"
    assert sent["auth"].startswith("Basic ")


def wp_post(id, title, raw, status="pending"):
    return {"id": id, "title": {"raw": title}, "content": {"raw": raw},
            "modified_gmt": "2026-12-26T01:02:03", "status": status}


def test_pending_threads_filters_other_posts(monkeypatch, fake_response):
    seen = {}

    def get(url, params=None, headers=None, **k):
        seen.update(params, auth=headers["Authorization"])
        return fake_response(200, [wp_post(1, "[Threads] A", "<p>a</p>"), wp_post(2, "Biasa", "<p>b</p>")])

    monkeypatch.setattr(wordpress.requests, "get", get)
    assert [p["id"] for p in wordpress.pending_threads("https://x/", "u", "p")] == [1]
    assert (seen["status"], seen["context"], seen["order"]) == ("pending", "edit", "asc")
    assert seen["auth"].startswith("Basic ")


def test_get_post_returns_raw_and_modified(monkeypatch, fake_response):
    def get(url, params=None, **k):
        assert url == "https://x/wp-json/wp/v2/posts/7" and params["context"] == "edit"
        return fake_response(200, wp_post(7, "T", "<p>a</p>"))

    monkeypatch.setattr(wordpress.requests, "get", get)
    assert wordpress.get_post("https://x", "u", "p", 7) == {
        "id": 7, "title": "T", "raw": "<p>a</p>", "modified": "2026-12-26T01:02:03", "status": "pending"}


def test_save_draft_forces_draft(monkeypatch, fake_response):
    sent = {}

    def post(url, json=None, headers=None, **k):
        sent.update(url=url, json=json)
        return fake_response(200, {"id": 9})

    monkeypatch.setattr(wordpress.requests, "post", post)
    wordpress.save_draft("https://x", "u", "p", 9, title="T", status="publish")
    assert sent["url"] == "https://x/wp-json/wp/v2/posts/9"
    assert sent["json"] == {"title": "T", "status": "draft"}


def test_existing_titles_reads_all_unpublished_statuses(monkeypatch, fake_response):
    seen = {}

    def get(url, params=None, **k):
        seen.update(params)
        return fake_response(200, [])

    monkeypatch.setattr(wordpress.requests, "get", get)
    wordpress.existing_titles("https://x", "u", "p")
    assert set(seen["status"].split(",")) == {"publish", "draft", "future", "pending", "private"}
