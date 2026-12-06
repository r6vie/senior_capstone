"""Sentences as a reader would count them: search quotes and tag evidence share these numbers."""

from trove.discovery.sentences import sentences


def test_abbreviations_and_times_stay_whole():
    text = "In practice, at 2 a.m. it is one charge nurse. Now I ask Dr. Lee first, e.g. about beds. Done."
    assert sentences(text) == [
        "In practice, at 2 a.m. it is one charge nurse.",
        "Now I ask Dr. Lee first, e.g. about beds.",
        "Done.",
    ]


def test_closing_quotes_and_brackets_stay_with_their_sentence():
    text = "He said “Stop.” Then I left. (It was late.) “Why?” she asked."
    assert sentences(text) == ["He said “Stop.”", "Then I left.", "(It was late.)", "“Why?” she asked."]


def test_whitespace_is_folded_and_a_last_fragment_is_kept():
    assert sentences("  One.\n\nTwo  three ") == ["One.", "Two three"]
    assert sentences("") == []
