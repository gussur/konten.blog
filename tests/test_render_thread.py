from artikel import render, thread_post

ANGLE = {"dikira": "longgar", "ternyata": "sempit", "karena": "jam bendera", "bekal": "cara hitung",
         "tambahan": [], "perbedaan": ["Utas menulis 900, sumber 940"]}


def box(**change):
    args = {"angle": ANGLE, "sources": [{"title": "A", "uri": "https://a.example"}],
            "titles": ["J1", "J2", "J3"], "meta": "Ringkas.", "issues": ["Panjang 500 kata"],
            "thread": "[Threads] utas <b>asli</b>\n\nDua."}
    return render.thread_note_box(**{**args, **change})


def test_thread_note_box():
    html = box()
    for part in ("Catatan otomatis (hapus sebelum terbit)", "longgar", "sempit", "jam bendera", "cara hitung",
                 "J1", "J2", "J3", "Ringkas.", "https://a.example", "Utas menulis 900", "Panjang 500 kata",
                 "&lt;b&gt;asli", "Dua."):
        assert part in html
    assert not thread_post.is_thread_import("Judul", html)


def test_empty_sections_hidden():
    html = box(angle={**ANGLE, "perbedaan": []}, issues=[])
    assert "berbeda" not in html and "Masalah" not in html


def test_owner_note_and_images_are_kept():
    html = box(note="bahas <wave>", images=["https://a.example/1.jpg"])
    assert "bahas &lt;wave&gt;" in html and '<img src="https://a.example/1.jpg"' in html
    assert "Arahanmu" not in box()
