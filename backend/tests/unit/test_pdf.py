"""Files for families. Names are written by people, so they may contain anything."""

from erp.adapters import pdf


def test_a_file_with_indian_scripts():
    body = "".join(f"<p>{pdf.text(n)}</p>" for n in ("क्षितिज", "தமிழ்ச்செல்வி", "محمد", "తెలుగు"))
    made = pdf.make("Report card", body)
    assert made.startswith(b"%PDF-")
    assert len(made) > 3000


def test_text_cannot_become_part_of_the_page():
    assert pdf.text('<img src="http://example.com">') == (
        "&lt;img src=&quot;http://example.com&quot;&gt;"
    )


def test_nothing_is_fetched():
    """A page that names an address is still made, without reading it."""
    made = pdf.make("Card", '<img src="file:///etc/passwd"><p>Text</p>')
    assert made.startswith(b"%PDF-")
    assert b"root:" not in made
