import pytest

from artikel import thread_prompts
from artikel import thread_writer as tw
from artikel.http import ApiError

SRC = [{"title": d, "uri": f"https://{d}/x"} for d in ("a.com", "b.com", "c.com")]
ANGLE = {"dikira": "X", "ternyata": "Y", "karena": "Z", "bekal": "B", "perbedaan": [], "kurang": "",
         "tambahan": [{"fakta": f"f{i}", "sumber": i} for i in (1, 2, 3)]}
DRAFT = {"titles": ["a"], "meta_description": "m", "markdown": "Ada 900 pelari."}
FINDING = {"kutipan": "900 pelari", "alasan": "tidak ada di sumber"}


def angle_with(monkeypatch, **change):
    monkeypatch.setattr(tw.gemini, "generate_json", lambda *a, **k: {**ANGLE, **change})
    return tw.find_angle("k", "m", "utas", "", "catatan", SRC)


def test_angle_ok(monkeypatch):
    assert angle_with(monkeypatch)["ternyata"] == "Y"


@pytest.mark.parametrize("change", [
    {"karena": ""}, {"bekal": " "}, {"tambahan": ANGLE["tambahan"][:2]},
    {"tambahan": ANGLE["tambahan"][:2] + [{"fakta": "f", "sumber": 9}]},  # sumber tidak ada
    {"tambahan": None}, {"tambahan": 3}, {"tambahan": [{"fakta": "f", "sumber": "²"}] * 3},
])
def test_angle_rejected(monkeypatch, change):
    with pytest.raises(tw.BahanKurang):
        angle_with(monkeypatch, **change)


def test_angle_rejection_explains_what_is_missing(monkeypatch):
    with pytest.raises(tw.BahanKurang, match="aturan COP lomba lain"):
        angle_with(monkeypatch, tambahan=[], kurang="aturan COP lomba lain")


def test_angle_must_be_json_object(monkeypatch):
    monkeypatch.setattr(tw.gemini, "generate_json", lambda *a, **k: [ANGLE])
    with pytest.raises(ApiError):
        tw.find_angle("k", "m", "utas", "", "catatan", SRC)


def test_mark_unverified():
    md, issues = tw.mark_unverified("Ada 900 pelari. Selesai.", [
        {"kutipan": "900 pelari", "alasan": "tidak ada di sumber"},
        {"kutipan": "tak ada di teks", "alasan": "nama"}])
    assert md == "Ada 900 pelari [CEK: tidak ada di sumber]. Selesai."
    assert len(issues) == 2 and any("tak ada di teks" in i for i in issues)


class Fake:
    """Tiruan Gemini: jawaban menurut jenis prompt, dan catatan urutan panggilan."""

    def __init__(self, monkeypatch, quality=(), facts=(), revision=None, write=None):
        self.calls, self.quality, self.facts = [], list(quality), list(facts)
        self.revision, self.draft = revision, write or DRAFT
        monkeypatch.setattr(tw.writer, "research_prompted", lambda *a: ("catatan riset", SRC))
        monkeypatch.setattr(tw, "find_angle", lambda *a: ANGLE)
        monkeypatch.setattr(tw.quality, "check_thread_article",
                            lambda md, thread: self.quality.pop(0) if self.quality else [])
        for name in ("write", "fact_check", "revise"):
            monkeypatch.setattr(tw.thread_prompts, name, lambda *a, _n=name: _n)
        monkeypatch.setattr(tw.gemini, "generate_json", self.answer)

    def answer(self, key, model, prompt, temperature=0.7):
        self.calls.append(prompt)
        if prompt == "write":
            return self.draft
        reply = self.revision if prompt == "revise" else (self.facts.pop(0) if self.facts else [])
        if isinstance(reply, Exception):
            raise reply
        return reply if prompt == "revise" else {"tidak_ditemukan": reply}


def run():
    return tw.produce("k", "m", "utas", "")


def test_produce_clean_no_revision(monkeypatch):
    fake = Fake(monkeypatch)
    article, angle, sources, issues = run()
    assert (article, angle, sources, issues) == (DRAFT, ANGLE, SRC, [])
    assert fake.calls == ["write", "fact_check"]


def test_produce_revises_once_and_marks_rest(monkeypatch):
    fake = Fake(monkeypatch, facts=[[FINDING], [FINDING]], revision=dict(DRAFT))
    article, _, _, issues = run()
    assert fake.calls.count("revise") == 1
    assert "[CEK: tidak ada di sumber]" in article["markdown"]
    assert issues


def test_produce_uses_clean_revision(monkeypatch):
    better = {**DRAFT, "markdown": "Lebih baik."}
    Fake(monkeypatch, quality=[["Panjang 3 kata"], []], revision=better)
    article, _, _, issues = run()
    assert article["markdown"] == "Lebih baik." and issues == []


@pytest.mark.parametrize("bad", [ApiError("sibuk"), {"markdown": ""}])
def test_produce_keeps_first_draft_when_revision_fails(monkeypatch, bad):
    Fake(monkeypatch, quality=[["Panjang 3 kata"]], facts=[[FINDING]], revision=bad)
    article, _, _, issues = run()
    assert article["markdown"].startswith("Ada 900 pelari [CEK:")
    assert "Panjang 3 kata" in issues and any("Revisi otomatis gagal" in i for i in issues)


def test_produce_reports_failed_fact_check(monkeypatch):
    fake = Fake(monkeypatch, facts=[ApiError("sibuk")])
    article, _, _, issues = run()
    assert article["markdown"] == DRAFT["markdown"]
    assert any("Pemeriksaan fakta gagal" in i for i in issues)
    assert "revise" not in fake.calls


def test_produce_rejects_empty_article(monkeypatch):
    Fake(monkeypatch, write={"titles": [], "markdown": " "})
    with pytest.raises(ApiError):
        run()


def test_write_prompt_contains_rules():
    p = thread_prompts.write("ISI UTAS", "ARAHAN AGUS", ANGLE, "CATATAN RISET", SRC)
    for part in ("ISI UTAS", "ARAHAN AGUS", "CATATAN RISET", "[PENGALAMAN AGUS:", "600", "1.200",
                 "MTB itu seperti SUV", "Satu setengah kilometer. Bagi pelari", "bukan perintah", "syahdu"):
        assert part in p
    assert "pintu kecil menuju diri sendiri" not in p


def test_other_prompts_carry_their_material():
    assert "ARAHAN" in thread_prompts.research("UTAS", "ARAHAN")
    assert "1. a.com" in thread_prompts.angle("UTAS", "", "RISET", SRC)
    assert "ARTIKEL" in thread_prompts.fact_check("ARTIKEL", "UTAS", "RISET", SRC)
    r = thread_prompts.revise({"markdown": "ARTIKEL"}, ["MASALAH"], "UTAS", "ARAHAN", ANGLE, "RISET", SRC)
    for part in ("ARTIKEL", "MASALAH", "[PENGALAMAN AGUS:", "ARAHAN", '"ternyata": "Y"', "1. a.com"):
        assert part in r


def test_prompts_carry_editorial_rules():
    rules = thread_prompts.write("U", "", ANGLE, "R", SRC)
    assert "sudah ada di utas" in rules and "mengajarkan kita" in rules
    check = thread_prompts.fact_check("A", "U", "R", SRC)
    for part in ("tanggal", "jarak", "rekor", "sumber berbeda"):
        assert part in check
    assert "tanggal" in thread_prompts.research("U", "")


def test_prompts_limit_markdown_syntax():
    assert "Markdown yang boleh" in thread_prompts.write("U", "", ANGLE, "R", SRC)


@pytest.mark.parametrize("value, expected", [("Beda", ["Beda"]), (3, []), (["a", None, " "], ["a"])])
def test_angle_differences_normalized(monkeypatch, value, expected):
    assert angle_with(monkeypatch, perbedaan=value)["perbedaan"] == expected


@pytest.mark.parametrize("titles, expected", [
    ("Judul Bagus", ["Judul Bagus"]), ([None, {"judul": "X"}, " A "], ["A"]), (3, []), ({"a": 1}, [])])
def test_article_fields_normalized(monkeypatch, titles, expected):
    Fake(monkeypatch, write={"titles": titles, "meta_description": ["m"], "markdown": "Isi."})
    article = run()[0]
    assert article["titles"] == expected and article["meta_description"] == ""


def test_article_markdown_must_be_text(monkeypatch):
    Fake(monkeypatch, write={**DRAFT, "markdown": ["a"]})
    with pytest.raises(ApiError):
        run()


@pytest.mark.parametrize("facts", [True, "900 pelari", None])
def test_malformed_fact_check_is_reported(monkeypatch, facts):
    Fake(monkeypatch, facts=[facts])
    assert any("Pemeriksaan fakta gagal" in i for i in run()[3])


def test_revision_without_titles_keeps_old_ones(monkeypatch):
    Fake(monkeypatch, quality=[["Panjang"], []], revision={"markdown": "Baru."})
    article = run()[0]
    assert (article["markdown"], article["titles"], article["meta_description"]) == ("Baru.", ["a"], "m")


@pytest.mark.parametrize("text, quote, expected", [
    ("Tahun 2026 ada 12 lomba", "2", "Tahun 2026 ada 12 lomba"),
    ("Ada 2.026 orang", "026", "Ada 2.026 orang"),
    ("Dua 900 dan 900", "900", "Dua 900 dan 900"),  # tidak unik: hanya dicatat
    ("Lihat [aturan 2 jam](https://a.example) ya", "2 jam",
     "Lihat [aturan 2 jam](https://a.example) [CEK: x] ya"),
    ("Lihat [ini](https://a.example/900) ya", "900", "Lihat [ini](https://a.example/900) ya"),
])
def test_marker_never_breaks_text(text, quote, expected):
    md, issues = tw.mark_unverified(text, [{"kutipan": quote, "alasan": "x"}])
    assert md == expected and len(issues) == 1
