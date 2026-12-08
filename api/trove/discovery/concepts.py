"""Search concepts: the words a member might search with that a chapter doesn't use (docs/design/smart-search.md).

A member types "food startup" or "hydrogen"; the chapter says "lassi company" or "fuel cells". The word match
(instant.py) only finds what a chapter writes, so each chapter also gets a few short concepts written once, at
write time, by one cheap Haiku call per book: other names, broader and narrower topics, and the goals the
chapter serves. They are matched like a chapter's words, at a lower weight, and never shown.

Every concept cites one of its chapter's sentences, and code keeps only those that do. A concept is stored with
a hash of its chapter's title and text, so an edited chapter's old concepts stop counting at once; the next
backfill writes new ones.

Stored in `search_concepts`, one document per book: {chapter_id: {"hash", "concepts"}}.
"""

import copy
import hashlib
import logging
import re
from datetime import UTC, datetime

from anthropic import APIError, transform_schema
from pydantic import BaseModel, Field, ValidationError
from pymongo.asynchronous.database import AsyncDatabase

from trove.ai.client import AIAway, Claude, ClaudeRefused, text_of
from trove.ai.prompts import load_prompt
from trove.books.service import chapter_text
from trove.discovery.sentences import sentences

CONCEPTS_MODEL = "claude-haiku-5-5"
# Bumped with any change to the prompt that changes what it writes.
PROMPT_VERSION = 1
MAX_CONCEPTS = 15
MAX_WORDS = 4
MAX_CHARS = 48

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


def check(raw: _Book, book: dict) -> dict[str, list[str]]:
    """{chapter_id: concepts} that hold: each cites a sentence its chapter has, is short, and is new."""
    given = {item.chapter_id: item for item in raw.chapters}
    kept: dict[str, list[str]] = {}
    for chapter in book.get("chapters", []):
        count = len(sentences(chapter_text(chapter)))
        found: list[str] = []
        for concept in given[chapter["id"]].concepts if chapter["id"] in given else []:
            text = _clean(concept.text)
            if (
                text
                and len(text) <= MAX_CHARS
                and len(text.split()) <= MAX_WORDS
                and 1 <= concept.sentence <= count
                and text not in found
            ):
                found.append(text)
            if len(found) >= MAX_CONCEPTS:
                break
        kept[chapter["id"]] = found
    return kept


async def expand_book(claude, book: dict) -> dict[str, list[str]] | None:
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
            thinking={"type": "disabled"},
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


def document(book: dict, concepts: dict[str, list[str]], *, model: str) -> dict:
    return {
        "_id": book["_id"],
        "author_id": book["author_id"],
        "chapters": {
            chapter["id"]: {"hash": chapter_hash(chapter), "concepts": concepts.get(chapter["id"], [])}
            for chapter in book.get("chapters", [])
        },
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


def stale(stored: dict | None, book: dict) -> bool:
    """Whether the book needs expanding: never expanded, an older prompt, or a chapter changed or added."""
    if not stored or stored.get("version") != PROMPT_VERSION:
        return True
    return len(current(stored, book)) != len(book.get("chapters", []))


async def load(database: AsyncDatabase, books: list[dict]) -> dict[str, list[str]]:
    """{chapter_id: concepts} for the books given, only where still current."""
    by_id = {book["_id"]: book for book in books}
    found: dict[str, list[str]] = {}
    async for stored in database.search_concepts.find({"_id": {"$in": list(by_id)}}):
        found |= current(stored, by_id[stored["_id"]])
    return found


async def forget(database: AsyncDatabase, book_ids: list[str]) -> None:
    await database.search_concepts.delete_many({"_id": {"$in": book_ids}})
