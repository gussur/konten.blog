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
