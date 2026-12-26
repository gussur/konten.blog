from artikel import thread_post as tp

RAW = ("<!-- wp:paragraph --><p>Catatan: bahas wave start</p><!-- /wp:paragraph -->"
       "<p>Pukul 06.30, pagar ditutup.<br>Lomba &amp; waktu.</p><p>Bagian dua.</p>"
       "<br><hr><p><i>Diimpor otomatis dari Utas Threads (2 bagian)</i></p>")


def test_parse_separates_note_and_cleans_html():
    assert tp.parse(RAW) == ("bahas wave start",
                             "Pukul 06.30, pagar ditutup.\nLomba & waktu.\n\nBagian dua.")


def test_parse_without_note():
    assert tp.parse("<p>Satu.</p>") == ("", "Satu.")


def test_parse_when_editor_removed_paragraph_tags():
    raw = "Catatan: arah\n\nSatu.\n\nDua.\n\n<hr />\n\n<i>Diimpor otomatis dari Utas Threads (2 bagian)</i>"
    assert tp.parse(raw) == ("arah", "Satu.\n\nDua.")


def test_failure_line_is_ignored_and_never_stacks():
    twice = tp.with_failure(tp.with_failure(RAW, "sumber < 3"), "kuota habis")
    assert twice.count(tp.FAIL_PREFIX) == 1
    assert "kuota habis" in twice and "sumber" not in twice
    assert tp.parse(twice) == tp.parse(RAW)


def test_failure_line_replaced_after_block_editor_saved_it():
    saved = "<!-- wp:paragraph -->\n<p>Gagal dikembangkan: lama</p>\n<!-- /wp:paragraph -->\n\n" + RAW
    result = tp.with_failure(saved, "baru")
    assert "lama" not in result and result.endswith(RAW)


def test_with_failure_escapes_reason():
    assert "sumber &lt; 3" in tp.with_failure(RAW, "sumber < 3")


def test_is_thread_import():
    assert tp.is_thread_import("Judul diganti", RAW)
    assert tp.is_thread_import("[Threads] Pukul 06.30", "<p>x</p>")
    assert not tp.is_thread_import("Artikel biasa", "<p>x</p>")


def test_literal_less_than_is_kept():
    raw = "<p>Pace < 6:00 aman untuk 10K.</p><p>Bagian dua > satu.</p>"
    assert tp.parse(raw)[1] == "Pace < 6:00 aman untuk 10K.\n\nBagian dua > satu."


def test_link_target_is_kept():
    raw = '<p>Lihat <a href="https://a.example/x?a=1&amp;b=2">aturan</a>.</p>'
    assert tp.parse(raw)[1] == "Lihat aturan (https://a.example/x?a=1&b=2)."


def test_images():
    raw = '<p>a</p><img class="x" src="https://a.example/1.jpg" alt=""/><img src="data:xx">'
    assert tp.images(raw) == ["https://a.example/1.jpg"]


def test_marker_line_removed_anywhere():
    assert tp.parse("<p>Satu.<br>Diimpor otomatis dari Utas Threads (1 bagian)</p>") == ("", "Satu.")


def test_note_variants():
    assert tp.parse("<p>Catatan : arah</p><p>Satu.</p>") == ("arah", "Satu.")
    raw = "<p>Gagal dikembangkan: kuota<br>Catatan: arah</p><p>Satu.</p>"
    assert tp.parse(raw) == ("arah", "Satu.")
    again = tp.with_failure(raw, "baru")
    assert tp.parse(again) == ("arah", "Satu.") and "kuota" not in again
    assert again.count("<p>") == again.count("</p>")
