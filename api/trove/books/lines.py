"""The short lines a book's pages need beyond its chapters (docs/design/system.md, "Build handoff: the book, reading
and editing"): a contents line under each chapter's title, and the author's Ask me about topics. One Haiku call sets
them from the book's own words, so they trace back to the member's answers as the chapters do (docs/trove.md §4).

Every path that writes a chapter's text comes through here: a new book from the interview, an approved revision, the
member's own edit (in the background, so autosave never waits on it), a book written from a talk (trove/talks), and
the backfill for books written before (trove/backfill_book_lines.py). The backfill alone may also shorten a summary
over 300 characters or a title over 60, by cutting its own words.
"""

import copy
import logging
import re
from dataclasses import dataclass, field

from anthropic import transform_schema
from pydantic import BaseModel
from pymongo.asynchronous.database import AsyncDatabase

from trove.ai.client import Claude, text_of
from trove.ai.prompts import load_prompt
from trove.ai.usage import cost_of
from trove.books.models import MAX_TOPIC, MAX_TOPICS
from trove.books.service import EditRefused, chapter_text, check_text
from trove.interview.engine import MAX_BLURB, MAX_BOOK_TITLE

logger = logging.getLogger(__name__)

FIT_MODEL = "claude-haiku-5-5"
FIT_EFFORT = "low"
MAX_TOKENS = 4000
# One line of serif italic 16 on the contents page (the handoff's right page, about 420px wide).
MAX_CONTENTS_LINE = 90
_FRAMING = re.compile(r"\b(this chapter|the chapter|the reader|this book|learn how)\b", re.I)


class _Line(BaseModel):
    chapter: int
    line: str


class _Fitted(BaseModel):
    lines: list[_Line] = []
    topics: list[str] = []
    summary: str | None = None
    title: str | None = None


@dataclass
class Fit:
    # Chapter id to its contents line, for each line that passed the checks.
    lines: dict[str, str] = field(default_factory=dict)
    topics: list[str] | None = None
    summary: str | None = None
    title: str | None = None
    cost: float = 0.0


def _passes(text: str) -> bool:
    try:
        check_text(text)
    except EditRefused:
        return False
    return True


def _words(text: str) -> set[str]:
    return {word.casefold().strip("'\u2019") for word in re.findall(r"[\w'\u2019]+", text)}


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+(?:[.,]\d+)?", text))


def usable_line(line: str, chapter: dict) -> str | None:
    """A line that fits, says something its title doesn't, and has no number the chapter doesn't."""
    line = " ".join(line.split())
    if not line or len(line) > MAX_CONTENTS_LINE or line.casefold() == chapter["title"].casefold():
        return None
    if not _numbers(line) <= _numbers(f"{chapter['title']} {chapter_text(chapter)}"):
        return None
    if _FRAMING.search(line) or not _passes(line):
        return None
    return line


def usable_topics(topics: list[str]) -> list[str] | None:
    kept: list[str] = []
    for topic in topics:
        topic = " ".join(topic.split()).rstrip(".")
        if (
            topic
            and len(topic) <= MAX_TOPIC
            and _passes(topic)
            and topic.casefold() not in map(str.casefold, kept)
        ):
            kept.append(topic)
    return kept[:MAX_TOPICS] or None


def usable_summary(summary: str, book: dict) -> str | None:
    """A shorter summary only if it is the old one cut: no number and no word the book doesn't already have."""
    summary = " ".join(summary.split())
    if len(summary) > MAX_BLURB:
        # The model often runs a little long: its last whole sentence that fits, as the interview's blurbs are cut.
        ends = [m.end() for m in re.finditer(r"[.!?](?=\s|$)", summary[: MAX_BLURB + 1])]
        summary = summary[: ends[-1]] if ends else ""
    said = f"{book.get('blurb') or ''} {' '.join(chapter_text(c) for c in book['chapters'])}"
    if not summary or len(summary) > MAX_BLURB or not _passes(summary):
        return None
    if not _numbers(summary) <= _numbers(said) or not _words(summary) <= _words(said) | {"and", "but", "so"}:
        return None
    return summary


def usable_title(title: str, book: dict) -> str | None:
    title = " ".join(title.split())
    if (
        not title
        or len(title) > MAX_BOOK_TITLE
        or not _words(title) <= _words(book["title"])
        or not _passes(title)
    ):
        return None
    return title


def _book_text(book: dict) -> str:
    chapters = "\n\n".join(
        f'<chapter number="{n}">\nTitle: {c["title"]}\n{chapter_text(c)}\n</chapter>'
        for n, c in enumerate(book["chapters"], start=1)
    )
    topics = book.get("ask_me_about") or []
    current = (
        f"\n\n<current_topics>\n{chr(10).join(f'- {t}' for t in topics)}\n</current_topics>" if topics else ""
    )
    return (
        f"<book>\nTitle: {book['title']}\nSummary: {book.get('blurb') or ''}\n\n{chapters}\n</book>{current}"
    )


async def fit(
    claude: Claude,
    book: dict,
    *,
    lines: list[str] | None = None,
    topics: bool = False,
    summary: bool = False,
    title: bool = False,
) -> Fit:
    """What was asked for, from one call: contents lines for the chapters with the ids in `lines`, topics, a
    shortened summary or title. A part that fails its check is left out, so the caller keeps what it had."""
    numbers = {c["id"]: n for n, c in enumerate(book["chapters"], start=1)}
    wanted = [numbers[chapter_id] for chapter_id in lines or [] if chapter_id in numbers]
    asks = ([f"lines for chapters {', '.join(map(str, wanted))}"] if wanted else []) + [
        name for name, on in (("topics", topics), ("summary", summary), ("title", title)) if on
    ]
    if not asks:
        return Fit()
    moved = copy.copy(claude)
    moved.model = FIT_MODEL
    response = await moved.create(
        max_tokens=MAX_TOKENS,
        system=load_prompt("books/fit"),
        output_config={
            "effort": FIT_EFFORT,
            "format": {"type": "json_schema", "schema": transform_schema(_Fitted)},
        },
        messages=[{"role": "user", "content": f"{_book_text(book)}\n\nSet: {'; '.join(asks)}."}],
    )
    raw = _Fitted.model_validate_json(text_of(response))
    by_number = {n: c for n, c in enumerate(book["chapters"], start=1)}
    found = Fit(cost=cost_of(FIT_MODEL, response.usage))
    for item in raw.lines:
        chapter = by_number.get(item.chapter)
        if item.chapter in wanted and chapter and (line := usable_line(item.line, chapter)):
            found.lines[chapter["id"]] = line
    found.topics = usable_topics(raw.topics) if topics else None
    found.summary = usable_summary(raw.summary, book) if summary and raw.summary else None
    found.title = usable_title(raw.title, book) if title and raw.title else None
    return found


async def save_lines(database: AsyncDatabase, book: dict, lines: dict[str, str]) -> None:
    """Each line only onto the chapter text it was written from: one edited meanwhile waits for its own refresh.
    `updated_at` stays, so this never makes a member's edit look stale."""
    for chapter in book["chapters"]:
        if (line := lines.get(chapter["id"])) is None:
            continue
        match = {"c.id": chapter["id"]} | ({"c.text": chapter["text"]} if "text" in chapter else {})
        await database.books.update_one(
            {"_id": book["_id"]}, {"$set": {"chapters.$[c].contents_line": line}}, array_filters=[match]
        )


async def refresh(
    database: AsyncDatabase, claude: Claude | None, book_id: str, chapter_ids: list[str] | None = None
) -> None:
    """Write the contents lines for `chapter_ids` (or every chapter without one), and topics for a book that never
    had any. A member who cleared their topics keeps none: only a missing field is filled. Best-effort: a book is
    never held up for a line."""
    if claude is None:
        return
    book = await database.books.find_one({"_id": book_id})
    if book is None:
        return
    wanted = (
        chapter_ids
        if chapter_ids is not None
        else [c["id"] for c in book["chapters"] if not c.get("contents_line")]
    )
    needs_topics = "ask_me_about" not in book
    if not wanted and not needs_topics:
        return
    try:
        found = await fit(claude, book, lines=wanted, topics=needs_topics)
    except Exception:
        logger.warning("Couldn't write the contents lines for book %s", book_id, exc_info=True)
        return
    await save_lines(database, book, found.lines)
    if found.topics:
        await database.books.update_one(
            {"_id": book_id, "ask_me_about": {"$exists": False}}, {"$set": {"ask_me_about": found.topics}}
        )
