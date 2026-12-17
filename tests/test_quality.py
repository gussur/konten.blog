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
