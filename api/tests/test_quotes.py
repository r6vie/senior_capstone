"""Short quotes for search results, with the searched words marked (discovery/quotes.py)."""

from trove.discovery import instant, quotes


def stems(*words: str) -> set[str]:
    return {instant.stem(w) for w in words}


def chapter(text: str) -> dict:
    return {"id": "c1", "title": "A chapter", "text": text}


LONG = (
    "We spent the first winter in a borrowed lab, running the same assay every night because the grant money "
    "would run out in March, and nobody on the team had ever written a budget, so I learned spreadsheets from "
    "a library book while the centrifuge spun and the lassi went warm on the bench."
)


def test_a_short_sentence_is_quoted_whole():
    assert quotes.clip("It worked the first time.") == ("It worked the first time.", [])


def test_a_long_sentence_is_cut_at_a_word_and_marked_as_cut():
    shown, _ = quotes.clip(LONG)
    assert len(shown) <= quotes.QUOTE_MAX and shown.endswith("…")
    assert LONG.startswith(shown[:-1].rstrip())
    assert shown[-2] != " " and LONG[len(shown) - 1] in " ,"


def test_a_late_match_stays_in_view_and_its_marks_follow_it():
    marks = quotes.marks_in(LONG, stems("lassi"))
    shown, kept = quotes.clip(LONG, marks)
    assert shown.startswith("…") and len(shown) <= quotes.QUOTE_MAX
    assert [shown[a:b] for a, b in kept] == ["lassi"]
    # Word for word: what's between the ellipses is the text's own.
    assert shown.strip("…") in LONG


def test_the_quote_is_the_sentence_with_the_searched_words_marked():
    text = (
        "I grew up in Akron and never thought about medicine. "
        "At the startup I learned to sell a medical device to hospitals, one committee at a time. "
        "It took two years."
    )
    found = quotes.quote(chapter(text), stems("hospital", "selling", "sell"))
    assert (
        found["text"]
        == "At the startup I learned to sell a medical device to hospitals, one committee at a time."
    )
    assert [found["text"][a:b] for a, b in found["marks"]] == ["sell", "hospitals"]


def test_a_hyphenated_word_is_marked_whole():
    found = quotes.quote(
        chapter("I was pre-med until junior year, then I switched to design."), stems("premed")
    )
    assert [found["text"][a:b] for a, b in found["marks"]] == ["pre-med"]


def test_a_short_sentence_takes_the_next_one_along():
    text = "Then came the lassi. Every Friday I made forty cups of it for the lab, and that's how I met my cofounder."
    found = quotes.quote(chapter(text), stems("lassi"))
    assert found["text"] == text and [found["text"][a:b] for a, b in found["marks"]] == ["lassi"]


def test_a_book_found_by_what_isnt_in_its_text_shows_a_good_sentence_unmarked():
    text = "So. I spent four years building batteries for electric buses before anyone would fund the idea. It paid off."
    found = quotes.quote(chapter(text), stems("fundraising", "medtech"))
    assert found["marks"] == []
    assert (
        found["text"]
        == "I spent four years building batteries for electric buses before anyone would fund the idea."
    )


def test_a_phrase_searched_as_one_word_is_marked_whole():
    found = quotes.quote(chapter("We sold a medical device to three hospitals."), stems("medtech"))
    assert [found["text"][a:b] for a, b in found["marks"]] == ["medical device"]
