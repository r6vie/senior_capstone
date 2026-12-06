"""The Librarian's catalogue: tags for every chapter on the shelf, each grounded in one of its sentences.

Design: docs/design/tagging.md. The vocabulary and the theme shelves are in `taxonomy.yaml`, which Josef
approves. One Sonnet call tags a whole book. The vocabulary is a cached block, and each chapter's sentences
are numbered so every tag can cite one. Code then keeps only what holds:
- a fixed tag must be in the vocabulary, cite a sentence of its own chapter, and not be a stretch
- a specific must appear word for word in the chapter, and an employer is never kept as one (search still
  finds employers through the text)
- each facet is capped, the surer tags first

Only the approved public text is read: the book's title and back cover, and each chapter's title and text.
Never a résumé or an interview.

Not wired to the shelf yet (that is Trove API's step 3). `scripts/tag_books.py` runs it over shelved books.
"""

import copy
import logging
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import UTC, datetime
from functools import cache
from pathlib import Path
from typing import Literal

import yaml
from anthropic import APIError, transform_schema
from pydantic import BaseModel, Field, ValidationError
from pymongo.asynchronous.database import AsyncDatabase

from trove.ai.client import Claude, ClaudeRefused, text_of
from trove.ai.prompts import load_prompt
from trove.ai.usage import BudgetExceeded
from trove.books.service import chapter_text

TAXONOMY_PATH = Path(__file__).with_name("taxonomy.yaml")
TAGGING_MODEL = "claude-sonnet-5-5"
# Bumped with any change to the prompt that changes what it tags, so stored tags say what made them.
PROMPT_VERSION = 1
FIXED = ("moment", "world", "takeaway", "stage")
MAX_PHRASE = 120
MAX_SPECIFIC = 60
# How hard the model thinks. The eval can try others (`--effort`, `--thinking`); these are what ships.
CALL_OPTIONS = {"effort": "medium", "thinking": "between_tools"}  # Sonnet 5.5 spells "off" this way

logger = logging.getLogger(__name__)


@cache
def vocabulary() -> dict:
    return yaml.safe_load(TAXONOMY_PATH.read_text(encoding="utf-8"))


def tag_ids(facet: str) -> list[str]:
    return [tag["id"] for tag in vocabulary()["facets"][facet]]


def tagging_version() -> str:
    return f"vocabulary {vocabulary()['version']}, prompt {PROMPT_VERSION}"


# Sentences. A period ends one only when a new sentence plainly starts after it, so "at 2 a.m. it is" and
# "Dr. Patel" stay whole and the numbers the model cites are the ones a reader would count.
_ABBREVIATIONS = {
    "a.m",
    "p.m",
    "e.g",
    "i.e",
    "dr",
    "mr",
    "mrs",
    "ms",
    "st",
    "vs",
    "etc",
    "no",
    "jr",
    "sr",
    "u.s",
}
# A sentence may end inside closing quotes or a bracket, and the next may open with them (straight or curly).
_END = re.compile(r"(?<=[.!?])[\"\u201d\u2019)]?(?=\s+[\"\u201c\u2018(]?[A-Z0-9])")


def sentences(text: str) -> list[str]:
    text = " ".join(text.split())
    found, start = [], 0
    for end in _END.finditer(text):
        sentence = text[start : end.end()]
        if sentence.rsplit(" ", 1)[-1].rstrip('.!?"\u201d\u2019)').casefold() in _ABBREVIATIONS:
            continue
        found.append(sentence.strip())
        start = end.end()
    found.append(text[start:].strip())
    return [s for s in found if s]


def _fold(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return " ".join(re.findall(r"[^\W_]+", "".join(c for c in decomposed if not unicodedata.combining(c))))


# What the model sees.


def vocabulary_text() -> str:
    """The vocabulary as the cached block: every tag with its definition, aliases and examples."""
    data = vocabulary()
    lines = [f'<vocabulary version="{data["version"]}">']
    for facet in FIXED:
        low, high = data["caps"][facet]
        lines.append(f"\n## {facet} ({low} to {high} per chapter)")
        for tag in data["facets"][facet]:
            lines.append(f"- {tag['id']}: {tag['definition']}")
            if tag.get("aliases"):
                lines.append(f"  aliases: {', '.join(tag['aliases'])}")
            for example in tag.get("examples") or []:
                if not example.startswith("("):
                    lines.append(f"  example: {example}")
    for facet in ("needs", "specifics"):
        low, high = data["caps"][facet]
        lines.append(f"\n## {facet}: {low} to {high} per chapter")
    lines.append("</vocabulary>")
    return "\n".join(lines)


def book_text(book: dict) -> str:
    """The book as the model reads it: its public text only, each chapter's sentences numbered."""
    parts = [f"<book>\nTitle: {book['title']}", f"Back cover: {book.get('blurb') or ''}"]
    for chapter in book.get("chapters", []):
        parts.append(f'\n<chapter id="{chapter["id"]}">\nChapter title: {chapter["title"]}')
        parts += [f"{n}. {s}" for n, s in enumerate(sentences(chapter_text(chapter)), start=1)]
        parts.append("</chapter>")
    parts.append("</book>")
    return "\n".join(parts)


# What the model returns. The fields are in the order a cataloguer would think: what it's about first.


class _Tag(BaseModel):
    tag: str
    fit: Literal["exact", "close", "stretch"] = Field(
        description="exact: the chapter is about this. close: clearly part of it. stretch: only touches it."
    )
    sentence: int = Field(description="The number of the chapter's sentence that shows it.")


class _Phrase(BaseModel):
    text: str = Field(description="Who this chapter would help, in the words a member might use.")
    sentences: list[int] = Field(description="The numbers of the sentences it comes from.")


class _Specific(BaseModel):
    text: str = Field(description="Copied exactly from the chapter.")
    kind: Literal["place", "program", "tool", "exam", "skill", "document", "role", "employer", "other"]
    sentence: int


class _Proposal(BaseModel):
    facet: Literal["moment", "world", "takeaway"]
    name: str = Field(description="A short proposed tag, in kebab-case.")
    sentence: int


class _Chapter(BaseModel):
    chapter_id: str
    moment: list[_Tag]
    world: list[_Tag]
    takeaway: list[_Tag]
    stage: list[_Tag]
    needs: list[_Phrase]
    specifics: list[_Specific]
    proposed: list[_Proposal] = Field(description="Only with an `other` tag: what it should be called.")


class _Book(BaseModel):
    chapters: list[_Chapter]


# What code keeps.


@dataclass
class Dropped:
    """What the checks threw away, by reason, so the eval and the backfill can show it."""

    reasons: dict[str, int] = field(default_factory=dict)

    def add(self, reason: str) -> None:
        self.reasons[reason] = self.reasons.get(reason, 0) + 1


def _evidence(numbered: list[str], number: int) -> str | None:
    return numbered[number - 1] if 1 <= number <= len(numbered) else None


def check_chapter(raw: _Chapter, chapter: dict, dropped: Dropped) -> dict:
    """One chapter's tags as stored: only those that hold, the surer ones first, each facet capped."""
    numbered = sentences(chapter_text(chapter))
    caps = vocabulary()["caps"]
    kept: dict = {"chapter_id": chapter["id"], "also": []}
    proposals_allowed = False
    for facet in FIXED:
        known = set(tag_ids(facet))
        tags, seen = [], set()
        # Beside a tag the model is sure of, one it is only fairly sure of was wrong about half the time on the
        # sample shelf, and it was what changed from run to run. So it isn't a tag (no shelf, no count), but
        # it is kept as `also`, with its evidence, for matching a member's need to the chapter.
        sure = any(t.fit == "exact" and t.tag in known for t in getattr(raw, facet))
        # Exact before close, keeping the model's order within each.
        for item in sorted(getattr(raw, facet), key=lambda t: t.fit != "exact"):
            evidence = _evidence(numbered, item.sentence)
            if item.tag not in known:
                dropped.add(f"{facet}: not in the vocabulary")
            elif item.fit == "stretch":
                dropped.add(f"{facet}: stretch")
            elif evidence is None:
                dropped.add(f"{facet}: no such sentence")
            elif item.tag in seen:
                dropped.add(f"{facet}: repeated")
            elif sure and item.fit == "close":
                if facet != "stage":
                    kept["also"].append(
                        {"facet": facet, "tag": item.tag, "sentence": item.sentence, "evidence": evidence}
                    )
                dropped.add(f"{facet}: close beside an exact one, kept as also")
            elif len(tags) >= caps[facet][1]:
                dropped.add(f"{facet}: over the cap")
            else:
                seen.add(item.tag)
                tags.append(
                    {"tag": item.tag, "fit": item.fit, "sentence": item.sentence, "evidence": evidence}
                )
                proposals_allowed |= item.tag == "other"
        kept[facet] = tags
    needs = []
    for phrase in raw.needs:
        text = " ".join(phrase.text.split())
        cited = [n for n in dict.fromkeys(phrase.sentences) if _evidence(numbered, n)]
        if not text or len(text) > MAX_PHRASE or not cited:
            dropped.add("needs: empty, too long or without evidence")
        elif len(needs) >= caps["needs"][1]:
            dropped.add("needs: over the cap")
        else:
            needs.append({"text": text, "sentences": cited})
    kept["needs"] = needs
    whole = _fold(f"{chapter['title']} {' '.join(numbered)}")
    specifics, seen = [], set()
    for item in raw.specifics:
        text = " ".join(item.text.split())
        folded = _fold(text)
        if item.kind == "employer":
            # Employers are found through the chapter's text by search, never kept as a tag.
            dropped.add("specifics: employer")
        elif not folded or len(text) > MAX_SPECIFIC or f" {folded} " not in f" {whole} ":
            dropped.add("specifics: not word for word in the chapter")
        elif folded in seen:
            dropped.add("specifics: repeated")
        elif len(specifics) >= caps["specifics"][1]:
            dropped.add("specifics: over the cap")
        else:
            seen.add(folded)
            specifics.append({"text": text, "kind": item.kind})
    kept["specifics"] = specifics
    kept["proposed"] = (
        [
            {"facet": p.facet, "name": p.name, "evidence": _evidence(numbered, p.sentence)}
            for p in raw.proposed
            if _evidence(numbered, p.sentence)
        ]
        if proposals_allowed
        else []
    )
    for facet in ("moment", "world", "takeaway", "needs"):
        if len(kept[facet]) < caps[facet][0]:
            dropped.add(f"{facet}: fewer than {caps[facet][0]} left")
    return kept


def check_book(raw: _Book, book: dict, dropped: Dropped) -> list[dict]:
    """Every chapter of the book, in its order, with what held. A chapter the model skipped has no tags."""
    given = {}
    for item in raw.chapters:
        if item.chapter_id in given:
            dropped.add("chapter: repeated")
        given.setdefault(item.chapter_id, item)
    unknown = set(given) - {c["id"] for c in book.get("chapters", [])}
    for _ in unknown:
        dropped.add("chapter: not in this book")
    empty = _Chapter(
        chapter_id="", moment=[], world=[], takeaway=[], stage=[], needs=[], specifics=[], proposed=[]
    )
    tagged = []
    for chapter in book.get("chapters", []):
        if chapter["id"] not in given:
            dropped.add("chapter: not tagged")
        tagged.append(check_chapter(given.get(chapter["id"], empty), chapter, dropped))
    return tagged


def on_tagging_model(claude: Claude) -> Claude:
    """The same client, with whatever guards it, on the tagging model. The scripted stand-in is kept."""
    if not hasattr(claude, "request"):
        return claude
    moved = copy.copy(claude)
    moved.model = TAGGING_MODEL
    return moved


@dataclass
class Tagged:
    chapters: list[dict]
    dropped: Dropped
    failed: bool = False


async def tag_book(claude, book: dict) -> Tagged:
    """Tags for every chapter of `book`. A failed call tags nothing and says so, never raises."""
    dropped = Dropped()
    try:
        response = await claude.create(
            max_tokens=6000,
            system=[
                {
                    "type": "text",
                    "text": load_prompt("discovery/tagging"),
                    "cache_control": {"type": "ephemeral"},
                }
            ],
            thinking={"type": CALL_OPTIONS["thinking"]},
            output_config={
                "effort": CALL_OPTIONS["effort"],
                "format": {"type": "json_schema", "schema": transform_schema(_Book)},
            },
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": vocabulary_text(), "cache_control": {"type": "ephemeral"}},
                        {"type": "text", "text": book_text(book)},
                    ],
                }
            ],
        )
        raw = _Book.model_validate_json(text_of(response))
    except (APIError, ClaudeRefused, BudgetExceeded, ValidationError, ValueError) as error:
        logger.warning("Tagging failed for a book: %s", type(error).__name__)
        return Tagged(chapters=[], dropped=dropped, failed=True)
    return Tagged(chapters=check_book(raw, book, dropped), dropped=dropped)


# Books and shelves.


def book_tags(chapters: list[dict]) -> dict[str, list[str]]:
    """A book's tags: the union of its chapters', in first-seen order."""
    return {
        facet: list(dict.fromkeys(t["tag"] for chapter in chapters for t in chapter.get(facet, [])))
        for facet in FIXED
    }


def _matches(chapter: dict, clause: dict) -> bool:
    return all({t["tag"] for t in chapter.get(facet, [])} & set(wanted) for facet, wanted in clause.items())


def shelves(tagged: dict[str, list[dict]]) -> list[dict]:
    """Each theme shelf with the books on it, from {book_id: chapters}. A book stands on a shelf when one of
    its chapters matches one of the shelf's clauses. A shelf under `min_books` books isn't shown."""
    data = vocabulary()
    found = []
    for shelf in data["shelves"]:
        books = [
            book_id
            for book_id, chapters in tagged.items()
            if any(_matches(chapter, clause) for chapter in chapters for clause in shelf["rule"])
        ]
        found.append({"name": shelf["name"], "book_ids": books, "shown": len(books) >= data["min_books"]})
    return found


# Storage. The backfill writes here; the shelve and edit hooks (Trove API, step 3) will too.


def catalogue_documents(book: dict, chapters: list[dict], *, model: str) -> list[dict]:
    now = datetime.now(UTC)
    return [
        {
            "_id": chapter["chapter_id"],
            "book_id": book["_id"],
            "author_id": book["author_id"],
            **{key: chapter[key] for key in (*FIXED, "also", "needs", "specifics", "proposed")},
            "version": tagging_version(),
            "model": model,
            "tagged_at": now,
        }
        for chapter in chapters
    ]


async def save_catalogue(database: AsyncDatabase, book: dict, documents: list[dict]) -> None:
    """Replace the book's stored tags. A chapter that no longer exists loses its tags."""
    await database.catalogue.delete_many(
        {"book_id": book["_id"], "_id": {"$nin": [d["_id"] for d in documents]}}
    )
    for document in documents:
        await database.catalogue.replace_one({"_id": document["_id"]}, document, upsert=True)
