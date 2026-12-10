"""Short quotes for search results, with the searched words marked (discovery/quotes.py)."""

from trove.discovery import facts, instant, quotes


def stems(*words: str) -> set[str]:
    return {instant.stem(w) for w in words}


def chapter(text: str, chapter_id: str = "c1") -> dict:
    return {"id": chapter_id, "title": "A chapter", "text": text}


def explain(text: str, matched: set[str], **kwargs) -> dict:
    found = chapter(text)
    return quotes.explain({"chapters": [found]}, found, matched, **kwargs)


def bold(found: dict) -> list[str]:
    return [found["quote"][a:b] for a, b in found["matches"]]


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
    found = explain(text, stems("hospital", "selling", "sell"))
    assert (
        found["quote"]
        == "At the startup I learned to sell a medical device to hospitals, one committee at a time."
    )
    assert bold(found) == ["sell", "hospitals"]


def test_a_hyphenated_word_is_marked_whole():
    found = explain("I was pre-med until junior year, then I switched to design.", stems("premed"))
    assert bold(found) == ["pre-med"]


def test_a_short_sentence_takes_the_next_one_along():
    text = "Then came the lassi. Every Friday I made forty cups of it for the lab, and that's how I met my cofounder."
    found = explain(text, stems("lassi"))
    assert found["quote"] == text and bold(found) == ["lassi"]


def test_a_phrase_searched_as_one_word_is_marked_whole():
    found = explain("We sold a medical device to three hospitals.", stems("medtech"))
    assert bold(found) == ["medical device"]


def test_text_matches_are_at_most_two_and_whole_words():
    found = explain("Pitching is hard; I pitched forty times and every pitch got better.", stems("pitch"))
    assert found["kind"] == "text" and bold(found) == ["Pitching", "pitched"]


def test_the_words_in_another_chapter_still_win_over_a_concept():
    scored, other = (
        chapter("We met in a basement.", "c1"),
        chapter("I learned to weld in that basement.", "c2"),
    )
    found = quotes.explain({"chapters": [scored, other]}, scored, stems("weld"))
    assert found["kind"] == "text" and found["chapter_id"] == "c2" and bold(found) == ["weld"]


def test_a_book_found_by_a_fact_shows_the_facts_phrase():
    phrases = facts.phrases(
        {
            "phrases": [{"kind": "organization", "text": "Acera Surgical"}],
            "schools": [{"degree": "BS", "year": 2015}],
        }
    )
    found = explain("I spent four years building batteries.", stems("2015"), fact_phrases=phrases)
    assert found["kind"] == "fact" and found["chapter_id"] is None
    assert found["quote"] == "CWRU class of 2015, BS" and bold(found) == ["2015"]
    found = explain("I spent four years building batteries.", stems("acera"), fact_phrases=phrases)
    assert found["quote"] == "Acera Surgical" and bold(found) == ["Acera"]


def test_a_book_found_by_a_related_idea_shows_the_sentence_it_came_from():
    text = "So. I spent four years building batteries for electric buses before anyone would fund the idea. It paid off."
    concepts = {"c1": [("raising money for hardware", 2)]}
    found = explain(text, stems("raising", "money"), concepts=concepts)
    assert found == {
        "kind": "concept",
        "quote": "I spent four years building batteries for electric buses before anyone would fund the idea.",
        "chapter_id": "c1",
        "chapter_title": "A chapter",
        "matches": [],
    }


def test_a_hyphenated_word_sharing_one_part_isnt_a_match():
    assert quotes.marks_in("About 90% goes to pre-fill.", stems("pre", "med", "premed")) == []


def test_a_fact_is_shown_as_the_member_said_it():
    phrases = facts.phrases({"phrases": [{"kind": "activity", "text": "Varsity swimming"}]})
    found = explain("I spent four years building batteries.", stems("swimming"), fact_phrases=phrases)
    assert found["kind"] == "fact" and found["quote"] == "Varsity swimming" and bold(found) == ["swimming"]


def test_offsets_count_as_the_web_page_does():
    found = explain("Our 🚀 launch day went badly.", stems("launch"))
    a, b = found["matches"][0]
    assert found["quote"].encode("utf-16-le")[a * 2 : b * 2].decode("utf-16-le") == "launch"
