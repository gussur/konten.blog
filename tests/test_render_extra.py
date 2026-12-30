from artikel import render


def test_link_with_quote_cannot_add_attributes():
    html = render.to_html('Lihat [ini](https://a.com/x"onmouseover="alert(1)).')
    assert 'onmouseover="' not in html
    assert "&quot;" in html
