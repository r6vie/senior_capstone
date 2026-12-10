"""New chapter titles for books written before chapters named core experiences (Josef, 2026-12-09): the title
says what the author has done that's worth a call ("Buying a business instead of starting one"), and the scene
the old title named moves to the contents line under it ("The Sunday a mechanic inspected every truck").

The chapter's text stays as it is; only its title and contents line change, and a title the member wrote
themselves is never touched. One Sonnet call a book: titles are what a reader decides on, so they get the
stronger model. Used by the backfill (trove/backfill_book_lines.py --retitle) and for the sample books.
"""

import copy
from dataclasses import dataclass, field

from anthropic import transform_schema
from pydantic import BaseModel

from trove.ai.client import Claude, text_of
from trove.ai.prompts import load_prompt
from trove.ai.usage import cost_of
from trove.books.lines import _book_text, _numbers, _passes, usable_line
from trove.books.service import chapter_text, title_edited
from trove.interview.engine import MAX_CHAPTER_TITLE

RETITLE_MODEL = "claude-sonnet-5-5"
RETITLE_EFFORT = "low"
MAX_TOKENS = 4000


class _Retitled(BaseModel):
    chapter: int
    title: str
    line: str


class _Retitles(BaseModel):
    chapters: list[_Retitled]


@dataclass
class Retitle:
    # Chapter id to its new (title, contents line), for each that passed the checks.
    chapters: dict[str, tuple[str, str]] = field(default_factory=dict)
    cost: float = 0.0


def usable_title(title: str, chapter: dict, others: list[str]) -> str | None:
    """A chapter title that fits, is new, and has no number its chapter doesn't."""
    title = " ".join(title.split()).rstrip(".")
    if not title or len(title) > MAX_CHAPTER_TITLE or not _passes(title):
        return None
    if title.casefold() in map(str.casefold, others):
        return None
    if not _numbers(title) <= _numbers(f"{chapter['title']} {chapter_text(chapter)}"):
        return None
    return title


async def retitle(claude: Claude, book: dict) -> Retitle:
    """New titles and lines for the book's chapters, except those whose title the member wrote. A chapter whose
    new title or line fails its check keeps both of its old ones."""
    if all(title_edited(c) for c in book["chapters"]):
        return Retitle()
    moved = copy.copy(claude)
    moved.model = RETITLE_MODEL
    response = await moved.create(
        max_tokens=MAX_TOKENS,
        system=load_prompt("books/retitle"),
        output_config={
            "effort": RETITLE_EFFORT,
            "format": {"type": "json_schema", "schema": transform_schema(_Retitles)},
        },
        messages=[{"role": "user", "content": _book_text(book)}],
    )
    raw = _Retitles.model_validate_json(text_of(response))
    by_number = {n: c for n, c in enumerate(book["chapters"], start=1)}
    found = Retitle(cost=cost_of(RETITLE_MODEL, response.usage))
    taken = [book["title"]]
    for item in raw.chapters:
        chapter = by_number.get(item.chapter)
        if chapter is None or title_edited(chapter) or chapter["id"] in found.chapters:
            continue
        title = usable_title(item.title, chapter, taken)
        line = title and usable_line(item.line, chapter | {"title": title})
        if title and line:
            taken.append(title)
            found.chapters[chapter["id"]] = (title, line)
    return found
