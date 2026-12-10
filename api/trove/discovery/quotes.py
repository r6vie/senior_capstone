"""Short quotes from a book's own words, for search results (Josef, 2026-12-09: "some are full paragraphs and that's
not what I want to read when searching").

A quote is one sentence of the chapter, word for word, or two when the first is short and both fit. It is at most
`QUOTE_MAX` characters: a longer sentence is cut at a word, after a comma or other pause when one is near, and the
cut is marked with "…". Nothing is ever reworded.

For a word-match result the quote is the sentence holding the most of what was searched, with `marks`, the
[start, end) character offsets of the matched words in the quote, so the page can mark them. A book found only by
what isn't in its text (search concepts, search facts, tags) gets a good sentence of its own and no marks.
"""

import re

from trove.books.service import chapter_text
from trove.discovery import instant
from trove.discovery.sentences import sentences
from trove.discovery.service import stands_alone

# About two lines beside a cover on a phone; a sentence of 25 to 35 words.
QUOTE_MAX = 220
# A sentence shorter than this takes the next one along, when both fit: "It worked." says little alone.
SHORT_SENTENCE = 80
# A cut prefers a pause (a comma, a semicolon, a dash) no more than this far before the plain word cut.
PAUSE_REACH = 60
ELLIPSIS = "…"

# A word as written, keeping its hyphens and apostrophes so its offsets are the text's own.
_TOKEN = re.compile(r"[^\W_]+(?:['\u2019-][^\W_]+)*")
_PAUSE = re.compile(r"[,;:]\s|\s[\u2014\u2013-]\s")


def marks_in(text: str, matched: set[str]) -> list[list[int]]:
    """The spans of `text` whose words are among the `matched` stems: "pre-med" whole when "premed" matched, and
    "medical device" when its one word, "medtech", did (instant.PHRASES)."""
    tokens = list(_TOKEN.finditer(text))
    found = []
    i = 0
    while i < len(tokens):
        if i + 1 < len(tokens):
            one = instant.PHRASES.get(
                f"{instant.fold(tokens[i].group())} {instant.fold(tokens[i + 1].group())}"
            )
            if one and instant.stem(one) in matched:
                found.append([tokens[i].start(), tokens[i + 1].end()])
                i += 2
                continue
        parts = instant.words(tokens[i].group())
        if ({instant.stem(p) for p in parts} | {instant.stem("".join(parts))}) & matched:
            found.append([tokens[i].start(), tokens[i].end()])
        i += 1
    return found


def _cut_end(text: str, limit: int) -> int:
    """Where to end `text` so it and an ellipsis fit in `limit`: after a pause if one is near, else at a word."""
    room = limit - len(ELLIPSIS)
    word = text.rfind(" ", 0, room + 1)
    word = word if word > 0 else room
    pauses = [m.start() + 1 for m in _PAUSE.finditer(text, 0, room + 1) if m.start() + 1 <= room]
    if pauses and word - pauses[-1] <= PAUSE_REACH:
        return pauses[-1] if text[pauses[-1] - 1] in ",;:" else pauses[-1] - 1
    return word


def clip(
    text: str, marks: list[list[int]] | None = None, limit: int = QUOTE_MAX
) -> tuple[str, list[list[int]]]:
    """`text` cut to `limit` characters, keeping the first mark in view, with the marks moved to match. Short text
    is returned whole."""
    marks = marks or []
    if len(text) <= limit:
        return text, marks
    start = 0
    if marks and marks[0][1] > limit - len(ELLIPSIS):
        # The match is late in a long sentence: open on the word (or the pause) before it, so it's in view.
        first = marks[0][0]
        earliest = max(0, marks[0][1] - (limit - 2 * len(ELLIPSIS)))
        pauses = [m.end() for m in _PAUSE.finditer(text, earliest, first) if m.end() >= earliest]
        start = pauses[0] if pauses else text.find(" ", earliest, first) + 1 or first
    body = text[start:]
    prefix = ELLIPSIS if start else ""
    if len(prefix) + len(body) > limit:
        end = _cut_end(body, limit - len(prefix))
        body = body[:end].rstrip(" ,;:\u2014\u2013-") + ELLIPSIS
    shift = len(prefix) - start
    kept = [[a + shift, b + shift] for a, b in marks if a >= start and b + shift <= len(prefix) + len(body)]
    return prefix + body, kept


def _with_next(found: list[str], i: int) -> str:
    sentence = found[i]
    if len(sentence) < SHORT_SENTENCE and i + 1 < len(found):
        both = f"{sentence} {found[i + 1]}"
        if len(both) <= QUOTE_MAX:
            return both
    return sentence


def good_sentence(text: str) -> str:
    """A sentence of the chapter that reads on its own as a quote, preferring one that fits whole; else its first."""
    found = sentences(text)
    fits = [s for s in found if stands_alone(s) and len(s) <= QUOTE_MAX]
    return (fits or [s for s in found if stands_alone(s)] or found or [""])[0]


def quote(chapter: dict, matched: set[str]) -> dict:
    """The quote for a search result from `chapter`: `{"chapter_id", "chapter_title", "text", "marks"}`."""
    text = chapter_text(chapter)
    found = sentences(text)
    scored = [(len({tuple(m) for m in marks_in(s, matched)}), i) for i, s in enumerate(found)]
    best = max(scored, key=lambda item: (item[0], -item[1]), default=(0, 0))
    if best[0]:
        passage = _with_next(found, best[1])
    else:
        passage = good_sentence(text)
        if passage in found and len(passage) < SHORT_SENTENCE:
            passage = _with_next(found, found.index(passage))
    shown, marks = clip(passage, marks_in(passage, matched) if best[0] else [])
    return {"chapter_id": chapter["id"], "chapter_title": chapter["title"], "text": shown, "marks": marks}
