import pytest

from artikel import render


@pytest.mark.parametrize("md, expected", [
    ("Batas *cut-off time* itu", "<p>Batas <em>cut-off time</em> itu</p>"),
    ("Batas _cut-off time_ itu", "<p>Batas <em>cut-off time</em> itu</p>"),
    ("__tebal__ dan ***keduanya***", "<p><strong>tebal</strong> dan <strong><em>keduanya</em></strong></p>"),
    ("**tebal dengan *miring* di dalam**", "<p><strong>tebal dengan <em>miring</em> di dalam</strong></p>"),
    ("<strong>a</strong> <i>b</i> <b>c</b>", "<p><strong>a</strong> <em>b</em> <strong>c</strong></p>"),
    ("`kode`", "<p>kode</p>"),
    ("sisa ** tanda", "<p>sisa tanda</p>"),
    (r"harga \*promo", "<p>harga *promo</p>"),
    ("5 * 3 * 2 dan nama_file_ini", "<p>5 * 3 * 2 dan nama_file_ini</p>"),
    ("[a *b*](https://x.id/a_b_c_d)", '<p><a href="https://x.id/a_b_c_d">a <em>b</em></a></p>'),
    ("pace < 6 <script>x</script>", "<p>pace &lt; 6 &lt;script&gt;x&lt;/script&gt;</p>"),
    ("Isi.\n\n# Judul", "<p>Isi.</p>\n<h2>Judul</h2>"),
    ("# Judul artikel\n\nIsi.", "<p>Isi.</p>"),
    ("## **Sub**", "<h2>Sub</h2>"),
    ("#### Kecil", "<h4>Kecil</h4>"),
    ("> satu\n> dua", "<blockquote><p>satu dua</p></blockquote>"),
    ("a\n\n---\n\nb", "<p>a</p>\n<hr>\n<p>b</p>"),
    ("1. a\n\n2. b", "<ol><li>a</li><li>b</li></ol>"),
    ("1. a\n\nsela\n\n2. b", '<ol><li>a</li></ol>\n<p>sela</p>\n<ol start="2"><li>b</li></ol>'),
    ("- a\n  lanjut\n- b", "<ul><li>a lanjut</li><li>b</li></ul>"),
    ("| A | B |\n|---|:--|\n| 1 | *2* |",
     "<table><thead><tr><th>A</th><th>B</th></tr></thead><tbody><tr><td>1</td><td><em>2</em></td></tr></tbody></table>"),
])
def test_to_html(md, expected):
    assert render.to_html(md) == expected


def test_plain_removes_markup():
    assert render.plain("**Judul** *bagus* & <i>rapi</i>") == "Judul bagus & rapi"


def test_markers_are_highlighted():
    html = render.to_html("Isi [PENGALAMAN AGUS: cerita *lama*] dan 900 [CEK: beda].")
    assert html.count("<mark") == 2
    assert "[PENGALAMAN AGUS: cerita <em>lama</em>]</mark>" in html and "[CEK: beda]</mark>" in html


def test_marker_warning_counts():
    text = render.marker_warning("a [CEK: x] b [CEK: y] [PENGALAMAN AGUS: z]")
    assert "3 penanda" in text and "2 [CEK]" in text and "1 [PENGALAMAN AGUS]" in text
    assert render.marker_warning("bersih") == ""
