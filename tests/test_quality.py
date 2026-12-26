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
