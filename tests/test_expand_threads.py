import copy

import pytest
import requests

import expand_threads as et
from artikel.http import ApiError

ANGLE = {"dikira": "a", "ternyata": "b", "karena": "c", "bekal": "d", "tambahan": [], "perbedaan": []}
ARTICLE = {"titles": ["Judul RAHASIA"], "meta_description": "Meta", "markdown": "## Sub\n\nIsi RAHASIA."}
SOURCES = [{"title": "A", "uri": "https://a.example"}]


def post(id):
    return {"id": id, "title": "[Threads] RAHASIA", "status": "pending", "modified": "t0",
            "raw": f"<p>Catatan: arah</p><p>Utas RAHASIA {id}.</p><p><i>Diimpor otomatis dari Utas Threads (1 bagian)</i></p>"}


class WP:
    def __init__(self, monkeypatch, n):
        self.posts = {i: post(i) for i in range(1, n + 1)}
        self.saved, self.save_error = {}, None
        monkeypatch.setattr(et.wordpress, "pending_threads", lambda *a: copy.deepcopy(list(self.posts.values())))
        monkeypatch.setattr(et.wordpress, "get_post", lambda u, n, p, id: dict(self.posts[id]))
        monkeypatch.setattr(et.wordpress, "save_draft", self.save)

    def save(self, url, user, pw, id, **fields):
        if self.save_error:
            raise self.save_error
        self.saved[id] = fields


@pytest.fixture
def setup(monkeypatch):
    for k, v in {"VERTEX_API_KEY": "g", "WP_URL": "https://wp", "WP_USERNAME": "u", "WP_APP_PASSWORD": "p"}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(et.gemini, "model_name", lambda *a: "gemini-x")

    def make(n=1, produce=lambda *a: (ARTICLE, ANGLE, SOURCES, [])):
        monkeypatch.setattr(et.thread_writer, "produce", produce)
        return WP(monkeypatch, n)
    return make


def raising(error):
    def produce(*a):
        raise error
    return produce


def run_red():
    with pytest.raises(SystemExit) as e:
        et.main()
    assert e.value.code == 1


def test_success_saves_article(setup):
    seen = []
    wp = setup(produce=lambda key, model, thread, note: seen.append((thread, note)) or (ARTICLE, ANGLE, SOURCES, []))
    et.main()
    assert seen == [("Utas RAHASIA 1.", "arah")]
    saved = wp.saved[1]
    assert (saved["title"], saved["excerpt"]) == ("Judul RAHASIA", "Meta")
    assert "Catatan otomatis" in saved["content"] and "<h2>Sub</h2>" in saved["content"]
    assert "Utas RAHASIA 1." in saved["content"] and "arah" in saved["content"]


def test_missing_titles_falls_back(setup):
    wp = setup(produce=lambda *a: ({**ARTICLE, "titles": []}, ANGLE, SOURCES, []))
    et.main()
    title = wp.saved[1]["title"]
    assert title and not title.startswith("[Threads]")


def test_not_enough_material_returns_thread_and_stays_green(setup, capsys):
    wp = setup(produce=raising(et.thread_writer.BahanKurang("Bahan belum cukup.")))
    et.main()
    assert wp.saved[1] == {"content": "<p>Gagal dikembangkan: Bahan belum cukup.</p>\n" + post(1)["raw"]}
    assert "::warning::" in capsys.readouterr().out


@pytest.mark.parametrize("error", [ApiError("kuota habis"), requests.Timeout("lama"), KeyError("content"),
                                   TypeError("x"), ValueError("x")])
def test_gemini_failure_returns_thread_and_is_red(setup, error):
    wp = setup(produce=raising(error))
    run_red()
    assert wp.saved[1]["content"].startswith("<p>Gagal dikembangkan:")
    assert wp.saved[1]["content"].endswith(post(1)["raw"])


@pytest.mark.parametrize("change", [{"modified": "t1"}, {"status": "draft"}])
@pytest.mark.parametrize("error", [None, ApiError("x")])
def test_edited_post_is_left_alone(setup, monkeypatch, change, error):
    wp = setup()

    def produce(*a):
        wp.posts[1].update(change)
        if error:
            raise error
        return ARTICLE, ANGLE, SOURCES, []

    monkeypatch.setattr(et.thread_writer, "produce", produce)
    if error:
        run_red()
    else:
        et.main()
    assert wp.saved == {}


def test_wordpress_save_failure_is_red_and_keeps_post_pending(setup):
    wp = setup()
    wp.save_error = ApiError("WordPress HTTP 500")
    run_red()
    assert wp.saved == {}


def test_no_pending_never_calls_gemini(setup, monkeypatch):
    setup(n=0)
    monkeypatch.setattr(et.gemini, "model_name", raising(AssertionError("Gemini dipanggil")))
    et.main()


def test_max_two_posts(setup):
    wp = setup(n=3)
    et.main()
    assert sorted(wp.saved) == [1, 2]


def test_one_failure_does_not_stop_next(setup):
    def produce(key, model, thread, note):
        if "1." in thread:
            raise ApiError("x")
        return ARTICLE, ANGLE, SOURCES, []
    wp = setup(n=2, produce=produce)
    run_red()
    assert wp.saved[2]["title"] == "Judul RAHASIA"


def test_missing_secret_is_red_without_touching_posts(setup, monkeypatch):
    wp = setup()
    monkeypatch.setenv("VERTEX_API_KEY", "")
    run_red()
    assert wp.saved == {}


@pytest.mark.parametrize("produce", [
    lambda *a: (ARTICLE, ANGLE, SOURCES, ["masalah RAHASIA"]),
    raising(ApiError("galat RAHASIA")),
    raising(et.thread_writer.BahanKurang("kurang RAHASIA")),
])
def test_logs_hide_content(setup, capsys, produce):
    setup(produce=produce)
    try:
        et.main()
    except SystemExit:
        pass
    out = "".join(capsys.readouterr())
    assert "RAHASIA" not in out and "1" in out


def test_title_and_excerpt_have_no_markup(setup):
    wp = setup(produce=lambda *a: ({**ARTICLE, "titles": ["**Judul** *A*"], "meta_description": "*M*"}, ANGLE, SOURCES, []))
    et.main()
    assert (wp.saved[1]["title"], wp.saved[1]["excerpt"]) == ("Judul A", "M")


def test_saved_draft_warns_about_markers(setup):
    wp = setup(produce=lambda *a: ({**ARTICLE, "markdown": "Isi [CEK: x]."}, ANGLE, SOURCES, []))
    et.main()
    assert "1 penanda" in wp.saved[1]["content"] and "<mark" in wp.saved[1]["content"]
