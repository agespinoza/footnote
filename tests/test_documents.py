from footnote.documents import load_passages, split_paragraphs


def test_paragraphs_are_grouped_up_to_the_limit():
    assert split_paragraphs(["aaaa", "bbbb", "cccc"], limit=9) == ["aaaa\nbbbb", "cccc"]


def test_a_long_paragraph_is_kept_whole():
    assert split_paragraphs(["a" * 50, "b"], limit=10) == ["a" * 50, "b"]


def test_every_document_is_loaded_with_text_and_link():
    passages = load_passages()
    assert {p.document for p in passages} == {
        "Airline refunds",
        "Lost or damaged baggage",
        "Small drones",
        "National parks",
    }
    assert all(p.text and p.heading and p.url.startswith("https://www.ecfr.gov/") for p in passages)
