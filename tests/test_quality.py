import pytest

from artikel import quality

SENT = "Aku mengayuh sepeda dari Bogor ke Puncak pagi itu. "  # 9 kata


def article(words_target=1000, takeaways=3, extra=""):
    body = SENT * (words_target // 9)
    items = "\n".join(f"- Butir praktis nomor {i}." for i in range(takeaways))
    return f"## Awal\n\n{body}{extra}\n\n## Yang bisa langsung kamu pakai\n\n{items}\n"


def test_check_draft_clean_passes():
    assert quality.check_draft(article()) == []


def test_check_draft_flags_banned_phrase():
    issues = quality.check_draft(article(extra=" Di relung hati yang syahdu."))
    assert any("relung" in i for i in issues)
    assert any("syahdu" in i for i in issues)


def test_check_draft_flags_short_and_few_takeaways():
    issues = quality.check_draft(article(words_target=300, takeaways=1))
    assert any("kata" in i for i in issues)
    assert any("butir" in i for i in issues)


def test_check_draft_flags_long_sentences():
    long_sentence = " ".join(["kata"] * 40) + ". "
    md = "## A\n\n" + long_sentence * 25 + "\n\n## Yang bisa langsung kamu pakai\n\n- a\n- b\n- c\n"
    assert any("kalimat" in i for i in quality.check_draft(md))


def words(prefix, n):
    return " ".join(f"{prefix}{i}" for i in range(n))


def test_overlap():
    t = words("a", 10)
    assert quality.overlap(t.upper() + ".", t) == 1.0
    assert quality.overlap(words("b", 20), t) == 0.0
    assert quality.overlap(t + " " + words("b", 30), t) == 0.25
    assert quality.overlap("", t) == 0.0


def test_overlap_ignores_headings():
    t = words("a", 10)
    assert quality.overlap(f"## {t}\n\n{words('b', 10)}", t) == 0.0


def test_thread_article_limits():
    ok = ". ".join(words(f"k{i}x", 10) for i in range(70)) + "."
    assert quality.check_thread_article(ok, "utas lain") == []
    assert any("Panjang" in i for i in quality.check_thread_article(words("b", 100), "utas"))
    assert any("Kemiripan" in i for i in quality.check_thread_article(ok, ok))


THREAD = "Selasa malam lalu saya lari 5,2 kilometer. Mau melambat, ya tinggal melambat."
BODY = ". ".join(words(f"k{i}x", 10) for i in range(70)) + "."


def test_marker_holding_story_from_thread_is_flagged():
    md = BODY + "\n\n[PENGALAMAN AGUS: Di sini saya teringat. Selasa malam lalu saya lari 5,2 kilometer.]"
    assert any("sudah ada di utas" in i for i in quality.check_thread_article(md, THREAD))


def test_marker_asking_for_story_is_fine():
    md = BODY + "\n\n[PENGALAMAN AGUS: ceritakan saat menjadi pemandu lari]"
    assert quality.check_thread_article(md, THREAD) == []


def test_preachy_closing_is_flagged():
    md = BODY + "\n\nKasus ini mengajarkan kita bahwa aturan bisa lupa. Ini pelajaran berharga."
    found = [i for i in quality.check_thread_article(md, "utas") if "petuah" in i]
    assert len(found) == 1 and "mengajarkan kita" in found[0] and "pelajaran berharga" in found[0]


def test_same_phrase_far_from_closing_is_fine():
    assert quality.check_thread_article("Pelatih mengajarkan kita teknik.\n\n" + BODY, "utas") == []


@pytest.mark.parametrize("text, bad", [
    ("Angka ini didapat dari target 75 menit dikurangi 60 menit.", True),
    ("Angka kegagalan ini didapat dari total 68 pelari.", True),
    ("Jika dihitung dengan mengurangi waktu A dengan waktu B, selisihnya 3 menit.", True),
    ("Data ini didapat dari panitia.", False),
])
def test_shown_arithmetic_is_flagged(text, bad):
    found = [i for i in quality.check_thread_article(text + "\n\n" + BODY, "utas") if "hitungan" in i]
    assert bool(found) is bad


def test_banned_phrase_matches_whole_words_only():
    from artikel import quality
    text = "## A\n" + "Kami berbisik pelan. Bisikannya tidak terdengar. " * 3
    assert not any("bisikan" in i for i in quality.check_draft(text, min_words=1, takeaway=False))
    assert any("bisikan" in i for i in quality.check_draft("Ada bisikan angin.", min_words=1, takeaway=False))
