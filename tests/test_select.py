import pytest

from artikel import prompts, select
from artikel.http import ApiError


def idea(title, fit, shareable, useful):
    return {"title": title, "angle": "", "keyword": "", "fit": fit, "shareable": shareable, "useful": useful, "reason": ""}


def test_choose_idea_highest_total():
    ideas = [idea("Ban tubeless untuk touring", 3, 3, 3), idea("Bawaan wajib bikepacking 3 hari", 5, 4, 5)]
    chosen, others = select.choose_idea(ideas, [])
    assert chosen["title"] == "Bawaan wajib bikepacking 3 hari"
    assert [o["title"] for o in others] == ["Ban tubeless untuk touring"]


def test_choose_idea_skips_similar_existing_title():
    ideas = [idea("Cara Merakit Sepeda Turing", 5, 5, 5), idea("Memilih sadel untuk jarak jauh", 3, 3, 3)]
    chosen, _ = select.choose_idea(ideas, ["Merakit Sepeda Turing Sendiri"])
    assert chosen["title"] == "Memilih sadel untuk jarak jauh"


def test_choose_idea_raises_when_all_similar():
    with pytest.raises(ApiError, match="Merakit Sepeda Turing Sendiri"):
        select.choose_idea([idea("Cara Merakit Sepeda Turing", 5, 5, 5)], ["Merakit Sepeda Turing Sendiri"])


def test_scoring_prompt_mentions_existing_titles():
    p = prompts.scoring_prompt([{"source": "google", "text": "lari pagi"}], ["Judul Lama Unik"])
    assert "Judul Lama Unik" in p
    assert "lari pagi" in p
    assert "merakit sepeda turing" in p.lower()


def test_banned_phrases_cover_poetic_words():
    for w in ("sejatinya", "relung", "syahdu", "semesta"):
        assert w in prompts.BANNED_PHRASES


def test_too_similar_catches_spelling_variant():
    assert select.too_similar("Merakit sepeda touring untuk pemula", "Merakit Sepeda Turing Sendiri")


def test_too_similar_catches_long_title_containing_old_one():
    assert select.too_similar("Panduan lengkap merakit sepeda turing murah untuk pemula 2027", "Merakit Sepeda Turing Sendiri")


def test_too_similar_ignores_one_word_old_title():
    assert not select.too_similar("Tips lari pagi untuk pemula", "Lari")


def test_choose_idea_tolerates_odd_gemini_shapes():
    ideas = [{"title": "Cara Packing Bikepacking", "fit": "4/5", "shareable": "5", "useful": None},
             {"fit": 5}, "teks lepas", {"title": "Lari Pagi", "fit": 1}]
    idea, others = select.choose_idea(ideas, [])
    assert idea["title"] == "Cara Packing Bikepacking"
    assert [o["title"] for o in others] == ["Lari Pagi"]


def test_ideas_from_handles_list_or_dict():
    assert select.ideas_from({"ideas": [{"title": "a"}]}) == [{"title": "a"}]
    assert select.ideas_from([{"title": "a"}]) == [{"title": "a"}]
    assert select.ideas_from("x") == []
