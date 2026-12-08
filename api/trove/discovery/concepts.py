"""Search concepts: the words a member might search with that a chapter doesn't use (docs/design/smart-search.md).

A member types "food startup" or "hydrogen"; the chapter says "lassi company" or "fuel cells". The word match
(instant.py) only finds what a chapter writes, so each chapter also gets a few short concepts written once, at
write time, by one cheap Haiku call per book: other names, broader and narrower topics, and the goals the
chapter serves. They are matched like a chapter's words, at a lower weight, and never shown.

Every concept cites one of its chapter's sentences, and code keeps only those that do. A concept is stored with
a hash of its chapter's title and text, so an edited chapter's old concepts stop counting at once; the next
backfill writes new ones.

Kept fresh as books change: publishing, an edit, a revision or an undo calls `refresh` in the background. Autosave
saves often, so a book expanded less than QUIET_SECONDS ago is only marked (`edited_at`), and `sweep`, run by
searches, expands it once its edits have been quiet that long. An expansion is claimed in the book's document
(`expanding_at`), so two API workers never expand the same book at once. Until then search ignores the edited chapters' old
concepts (their hash no longer matches) and finds them by their own words.

Stored in `search_concepts`, one document per book: {chapter_id: {"hash", "concepts", "cites"}}, where `cites`
holds each concept's sentence number, so the Librarian's look over the whole shelf can quote the sentence a concept
came from (ask.py, "The fallback").
"""

import asyncio
import copy
import hashlib
import logging
import re
from datetime import UTC, datetime, timedelta

from anthropic import APIError, transform_schema
from pydantic import BaseModel, Field, ValidationError
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import DuplicateKeyError

from trove.ai.client import AIAway, Claude, ClaudeRefused, text_of
from trove.ai.prompts import load_prompt
from trove.books.service import chapter_text, get_public_book
from trove.discovery.sentences import sentences

CONCEPTS_MODEL = "claude-haiku-5-5"
# Bumped with any change to the prompt that changes what it writes.
PROMPT_VERSION = 2
MAX_CONCEPTS = 15
MAX_WORDS = 4
MAX_CHARS = 48
# Autosave: a book expanded this recently waits until its edits have been quiet this long.
QUIET_SECONDS = 60
# A search starts a sweep at most this often, and a sweep expands at most this many books.
SWEEP_SECONDS = 30
SWEEP_BOOKS = 3
# A claim on a book's expansion lapses after this long, in case the worker that made it died mid-call.
CLAIM_SECONDS = 120
# Off only in tests that don't expect the extra call.
ON_EDIT = True

logger = logging.getLogger(__name__)


class _Concept(BaseModel):
    text: str = Field(description="1 to 4 plain lowercase words a member might search with.")
    sentence: int = Field(description="The number of the chapter's sentence it comes from.")


class _Chapter(BaseModel):
    chapter_id: str
    concepts: list[_Concept]


class _Book(BaseModel):
    chapters: list[_Chapter]


def on_concepts_model(claude: Claude) -> Claude:
    """The same client, with whatever guards it, on the fast model. The scripted stand-in is kept."""
    if not hasattr(claude, "request"):
        return claude
    moved = copy.copy(claude)
    moved.model = CONCEPTS_MODEL
    return moved


def chapter_hash(chapter: dict) -> str:
    return hashlib.sha256(f"{chapter['title']}\n{chapter_text(chapter)}".encode()).hexdigest()[:16]


def book_text(book: dict) -> str:
    """The book as the call reads it: title, back cover, and each chapter with numbered sentences. Never the
    author's name."""
    parts = [f"<book>\nTitle: {book['title']}\nBack cover: {book.get('blurb') or ''}"]
    for chapter in book.get("chapters", []):
        numbered = "\n".join(f"{n}. {s}" for n, s in enumerate(sentences(chapter_text(chapter)), start=1))
        parts.append(f'<chapter id="{chapter["id"]}">\n{chapter["title"]}\n{numbered}\n</chapter>')
    return "\n".join(parts) + "\n</book>"


def _clean(text: str) -> str:
    return " ".join(re.sub(r"[^\w\s'&+-]", " ", text.casefold()).split())


Concept = tuple[str, int]
"""A concept's words and the number of the sentence it came from."""


def check(raw: _Book, book: dict) -> dict[str, list[Concept]]:
    """{chapter_id: concepts} that hold: each cites a sentence its chapter has, is short, and is new."""
    given = {item.chapter_id: item for item in raw.chapters}
    kept: dict[str, list[Concept]] = {}
    for chapter in book.get("chapters", []):
        count = len(sentences(chapter_text(chapter)))
        found: list[Concept] = []
        for concept in given[chapter["id"]].concepts if chapter["id"] in given else []:
            text = _clean(concept.text)
            if (
                text
                and len(text) <= MAX_CHARS
                and len(text.split()) <= MAX_WORDS
                and 1 <= concept.sentence <= count
                and text not in {t for t, _ in found}
            ):
                found.append((text, concept.sentence))
            if len(found) >= MAX_CONCEPTS:
                break
        kept[chapter["id"]] = found
    return kept


async def expand_book(claude, book: dict) -> dict[str, list[Concept]] | None:
    """The concepts for every chapter of `book`, or None when the call fails. Never raises."""
    try:
        response = await claude.create(
            max_tokens=3000,
            system=[
                {
                    "type": "text",
                    "text": load_prompt("discovery/concepts"),
                    "cache_control": {"type": "ephemeral"},
                }
            ],
            thinking={"type": "adaptive"},
            output_config={
                "effort": "low",
                "format": {"type": "json_schema", "schema": transform_schema(_Book)},
            },
            messages=[{"role": "user", "content": [{"type": "text", "text": book_text(book)}]}],
        )
        return check(_Book.model_validate_json(text_of(response)), book)
    except (APIError, AIAway, ClaudeRefused, ValidationError, ValueError) as error:
        logger.warning("Search concepts failed for a book: %s", type(error).__name__)
        return None


def document(book: dict, concepts: dict[str, list[Concept]], *, model: str) -> dict:
    def chapter(c: dict) -> dict:
        found = concepts.get(c["id"], [])
        return {"hash": chapter_hash(c), "concepts": [t for t, _ in found], "cites": [n for _, n in found]}

    return {
        "_id": book["_id"],
        "author_id": book["author_id"],
        "chapters": {c["id"]: chapter(c) for c in book.get("chapters", [])},
        "version": PROMPT_VERSION,
        "model": model,
        "made_at": datetime.now(UTC),
    }


async def save(database: AsyncDatabase, stored: dict) -> None:
    await database.search_concepts.replace_one({"_id": stored["_id"]}, stored, upsert=True)


def current(stored: dict | None, book: dict) -> dict[str, list[str]]:
    """The stored concepts still true of the book: a chapter edited since keeps none until it's expanded again."""
    if not stored:
        return {}
    chapters = stored.get("chapters", {})
    return {
        chapter["id"]: chapters[chapter["id"]]["concepts"]
        for chapter in book.get("chapters", [])
        if chapter["id"] in chapters and chapters[chapter["id"]]["hash"] == chapter_hash(chapter)
    }


def cited(stored: dict | None, book: dict) -> dict[str, list[Concept]]:
    """`current`, each concept with its sentence number (0 when stored before cites were kept)."""
    if not stored:
        return {}
    chapters = stored.get("chapters", {})
    return {
        chapter_id: list(zip(found, chapters[chapter_id].get("cites") or [0] * len(found), strict=False))
        for chapter_id, found in current(stored, book).items()
    }


def stale(stored: dict | None, book: dict) -> bool:
    """Whether the book needs expanding: never expanded, an older prompt, or a chapter changed or added."""
    if not stored or stored.get("version") != PROMPT_VERSION:
        return True
    return len(current(stored, book)) != len(book.get("chapters", []))


async def load(database: AsyncDatabase, books: list[dict]) -> dict[str, list[Concept]]:
    """{chapter_id: concepts with their sentence numbers} for the books given, only where still current."""
    by_id = {book["_id"]: book for book in books}
    found: dict[str, list[Concept]] = {}
    async for stored in database.search_concepts.find({"_id": {"$in": list(by_id)}}):
        found |= cited(stored, by_id[stored["_id"]])
    return found


async def forget(database: AsyncDatabase, book_ids: list[str]) -> None:
    await database.search_concepts.delete_many({"_id": {"$in": book_ids}})


# Keeping them fresh.

_swept_at = 0.0
_sweeps: set[asyncio.Task] = set()


async def _mark_edited(database: AsyncDatabase, book: dict, now: datetime) -> None:
    await database.search_concepts.update_one(
        {"_id": book["_id"]},
        {"$set": {"edited_at": now}, "$setOnInsert": {"author_id": book["author_id"]}},
        upsert=True,
    )


async def _claim(database: AsyncDatabase, book: dict, now: datetime) -> bool:
    """Claim the book's expansion, in the database so that every API worker sees it: false when another call
    holds a claim that hasn't lapsed."""
    lapsed = now - timedelta(seconds=CLAIM_SECONDS)
    try:
        await database.search_concepts.update_one(
            {
                "_id": book["_id"],
                "$or": [{"expanding_at": {"$exists": False}}, {"expanding_at": {"$lt": lapsed}}],
            },
            {"$set": {"expanding_at": now}, "$setOnInsert": {"author_id": book["author_id"]}},
            upsert=True,
        )
    except DuplicateKeyError:
        # The document exists with a live claim, so the upsert tried to insert a second one.
        return False
    return True


async def refresh(database: AsyncDatabase, claude, book_id: str, *, waited: bool = False) -> bool:
    """Expand a shelved book whose concepts are stale, or mark it for the sweep when it was expanded within
    QUIET_SECONDS (unless `waited`: the sweep's own call). Whether it expanded. Never raises: a book left stale is
    found by its own words, and the next sweep tries again."""
    if not ON_EDIT:
        return False
    try:
        book = await get_public_book(database, book_id)
        if book is None:
            return False
        stored = await database.search_concepts.find_one({"_id": book_id})
        if not stale(stored, book):
            if stored and "edited_at" in stored:
                await database.search_concepts.update_one({"_id": book_id}, {"$unset": {"edited_at": ""}})
            return False
        now = datetime.now(UTC)
        made = (stored or {}).get("made_at")
        recent = made is not None and now - made < timedelta(seconds=QUIET_SECONDS)
        if (recent and not waited) or not await _claim(database, book, now):
            await _mark_edited(database, book, now)
            return False
        found = await expand_book(on_concepts_model(claude), book)
        if found is None:
            await database.search_concepts.update_one(
                {"_id": book_id}, {"$set": {"edited_at": now}, "$unset": {"expanding_at": ""}}
            )
            return False
        # A fresh document: no `edited_at` and no claim, so the sweep leaves it.
        await save(database, document(book, found, model=getattr(claude, "model", CONCEPTS_MODEL)))
        return True
    except Exception:
        logger.exception("Refreshing a book's search concepts failed")
        return False


async def sweep(database: AsyncDatabase, claude) -> int:
    """Expand the books whose edits have been quiet for QUIET_SECONDS, a few at a time. How many it expanded."""
    cutoff = datetime.now(UTC) - timedelta(seconds=QUIET_SECONDS)
    waiting = database.search_concepts.find({"edited_at": {"$lte": cutoff}}, {"_id": 1}).limit(SWEEP_BOOKS)
    done = 0
    async for stored in waiting:
        done += await refresh(database, claude, stored["_id"], waited=True)
    return done


def sweep_soon(database: AsyncDatabase, claude) -> None:
    """Start a sweep in the background, at most once every SWEEP_SECONDS. For the search route, which runs often."""
    global _swept_at
    now = asyncio.get_running_loop().time()
    if not ON_EDIT or claude is None or now - _swept_at < SWEEP_SECONDS:
        return
    _swept_at = now
    task = asyncio.create_task(sweep(database, claude))
    _sweeps.add(task)
    task.add_done_callback(_sweeps.discard)
