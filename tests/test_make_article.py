import pytest

import make_article
from artikel import render
from artikel.http import ApiError

IDEA = {"title": "Bawaan bikepacking 3 hari", "angle": "minimalis", "keyword": "bikepacking",
        "fit": 5, "shareable": 4, "useful": 5, "reason": "dicari pemula"}
SOURCES = [{"title": "Sumber A", "uri": "https://a.example"}, {"title": "Sumber B", "uri": "https://b.example"}]
ARTICLE = {"titles": ["Judul 1", "Judul 2", "Judul 3"], "meta_description": "Ringkas.",
           "markdown": "## Awal\n\nIsi **tebal** dan [tautan](https://x.example).\n\n## Yang bisa langsung kamu pakai\n\n- satu\n- dua\n- tiga\n"}


def test_to_html_basic_blocks():
    html = render.to_html("## Judul\n\nParagraf **tebal** [t](https://u).\n\n- a\n- b\n\n1. x\n2. y\n")
    assert "<h2>Judul</h2>" in html
    assert "<strong>tebal</strong>" in html
    assert '<a href="https://u">t</a>' in html
    assert "<ul><li>a</li><li>b</li></ul>" in html
    assert "<ol><li>x</li><li>y</li></ol>" in html
    assert "<p>Paragraf" in html


def test_note_box_contains_sources_and_issues():
    box = render.note_box(IDEA, [dict(IDEA, title="Ide kalah")], SOURCES, ARTICLE["titles"], "Ringkas.", ["Panjang 500 kata"])
    assert "Catatan otomatis (hapus sebelum terbit)" in box
    assert "https://a.example" in box and "Ide kalah" in box
    assert "Judul 2" in box and "Panjang 500 kata" in box
    assert "14/15" in box


@pytest.fixture
def env(monkeypatch):
    for k, v in {"VERTEX_API_KEY": "g", "WP_URL": "https://wp", "WP_USERNAME": "u",
                 "WP_APP_PASSWORD": "p", "THREADS_ACCESS_TOKEN": "t"}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(make_article.gemini, "model_name", lambda pref="": "gemini-x")
    monkeypatch.setattr(make_article.wordpress, "existing_titles", lambda *a: ["Judul lama"])
    monkeypatch.setattr(make_article.ideas, "collect_candidates", lambda t: [{"source": "google", "text": "bikepacking"}])
    monkeypatch.setattr(make_article.gemini, "generate_json", lambda *a, **k: {"ideas": [IDEA]})
    monkeypatch.setattr(make_article.writer, "produce", lambda *a: (ARTICLE, SOURCES, []))


def test_main_happy_path_creates_draft(env, monkeypatch, capsys):
    sent = {}
    monkeypatch.setattr(make_article.wordpress, "create_draft",
                        lambda url, u, p, title, html, excerpt: sent.update(title=title, html=html, excerpt=excerpt) or 9)
    make_article.main()
    assert sent["title"] == "Judul 1"
    assert sent["excerpt"] == "Ringkas."
    assert "Catatan otomatis" in sent["html"] and "<h2>Awal</h2>" in sent["html"]
    assert "Draf dibuat (ID: 9)" in capsys.readouterr().out


def test_main_exits_1_on_api_error(env, monkeypatch, capsys):
    def boom(*a):
        raise ApiError("Riset kurang sumber (1 sumber)")

    monkeypatch.setattr(make_article.writer, "produce", boom)
    with pytest.raises(SystemExit) as e:
        make_article.main()
    assert e.value.code == 1
    assert "::error::Riset kurang sumber" in capsys.readouterr().out


def test_main_warns_on_remaining_quality_issues(env, monkeypatch, capsys):
    monkeypatch.setattr(make_article.writer, "produce", lambda *a: (ARTICLE, SOURCES, ["Panjang 500 kata"]))
    monkeypatch.setattr(make_article.wordpress, "create_draft", lambda *a: 3)
    make_article.main()
    assert "::warning::" in capsys.readouterr().out


def test_main_exits_1_on_network_error(env, monkeypatch, capsys):
    import requests

    def timeout(*a):
        raise requests.Timeout("read timed out")

    monkeypatch.setattr(make_article.wordpress, "existing_titles", timeout)
    with pytest.raises(SystemExit) as e:
        make_article.main()
    assert e.value.code == 1
    assert "::error::" in capsys.readouterr().out


def test_title_and_excerpt_have_no_markup(env, monkeypatch):
    sent = []
    article = {**ARTICLE, "titles": ["**Judul** *A*"], "meta_description": "*M*"}
    monkeypatch.setattr(make_article.writer, "produce", lambda *a: (article, SOURCES, []))
    monkeypatch.setattr(make_article.wordpress, "create_draft", lambda *a: sent.append((a[3], a[5])) or 9)
    make_article.main()
    assert sent == [("Judul A", "M")]


def test_saved_draft_warns_about_markers(env, monkeypatch):
    sent = []
    article = {**ARTICLE, "markdown": "Isi [PENGALAMAN AGUS: x]."}
    monkeypatch.setattr(make_article.writer, "produce", lambda *a: (article, SOURCES, []))
    monkeypatch.setattr(make_article.wordpress, "create_draft", lambda *a: sent.append(a[4]) or 9)
    make_article.main()
    assert "1 penanda" in sent[0]
