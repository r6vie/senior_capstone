"""Books made for people who haven't joined Trove yet ("unclaimed" books), seeded from a folder of files.

An unclaimed book reads like any other: it's on the shelf, in the reader, in search and in recommendations, with
the author's full name only. Nobody can check it out until its person claims it (Josef, 2026-12-07); the claim
flow itself isn't built yet. On the `books` document:

    unclaimed      True
    unclaimed_key  the seed file's stable key for the person, so seeding again updates instead of duplicating
    author_id      "unclaimed-<book id>": a placeholder, never a member's id

What we know about the person (their email, and notes for their interview later) goes in a private claim record
owned by auth (`trove.auth.claims`), never on the book.

Run it with `python3 scripts/seed_unclaimed.py <folder>`; see that script for the options. The folder holds one JSON
file per person, in the shape of `unclaimed_example/rosa-delgado.json`:

    key        stable id for the person: lowercase letters, digits and hyphens. Keep it when anything else changes.
    full_name  as the book shows it
    email      for the claim email later; private
    title, blurb
    design     a watercolour cover, "watercolor/<name>" (books/models.py, Design)
    chapters   3 to 5 of {title, text, quotes}: each chapter needs at least one grounding quote, the person's own
               words from their interview material that the chapter rests on
    source     anything (object, list or text): what we know about them and their material. Private, never served.
"""

import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated
from uuid import NAMESPACE_URL, uuid5

from pydantic import BaseModel, ConfigDict, EmailStr, Field, ValidationError, field_validator, model_validator
from pymongo.asynchronous.database import AsyncDatabase

from trove.auth.claims import claimed_emails, remove_claims, save_claim
from trove.auth.service import user_id_by_email
from trove.books.models import (
    DEFAULT_COPIES,
    MAX_BOOK_TITLE,
    MAX_CHAPTER_TEXT,
    MAX_CHAPTER_TITLE,
    Design,
)
from trove.books.service import WHITE_COVER, EditRefused, check_text
from trove.interview.engine import MAX_BLURB, MAX_CHAPTERS, MIN_CHAPTERS

PLACEHOLDER_PREFIX = "unclaimed-"
MAX_QUOTE = 600
Text = Annotated[str, Field(min_length=1)]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class SeedChapter(_Strict):
    title: Text = Field(max_length=MAX_CHAPTER_TITLE)
    text: Text = Field(max_length=MAX_CHAPTER_TEXT)
    # Grounding: every chapter rests on the person's own words, as a real book's chapters do.
    quotes: list[Annotated[str, Field(min_length=1, max_length=MAX_QUOTE)]] = Field(min_length=1)


class SeedPerson(_Strict):
    key: str = Field(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$", max_length=80)
    full_name: Text = Field(max_length=120)
    email: EmailStr
    title: Text = Field(max_length=MAX_BOOK_TITLE)
    blurb: Text = Field(max_length=MAX_BLURB)
    design: Design
    chapters: list[SeedChapter] = Field(min_length=MIN_CHAPTERS, max_length=MAX_CHAPTERS)
    source: object = None

    @field_validator("email")
    @classmethod
    def lowercase(cls, value: str) -> str:
        return value.lower()

    @model_validator(mode="after")
    def no_contact_details(self) -> "SeedPerson":
        # The same rule as a member's own edits: contact details are shared only on an accepted checkout.
        try:
            check_text(
                self.title,
                self.blurb,
                *(text for chapter in self.chapters for text in (chapter.title, chapter.text)),
            )
        except EditRefused as error:
            raise ValueError(error.detail) from None
        return self


def book_id_of(key: str) -> str:
    return str(uuid5(NAMESPACE_URL, f"trove-unclaimed-book-{key}"))


def is_placeholder_author(author_id: str) -> bool:
    return author_id.startswith(PLACEHOLDER_PREFIX)


def book_document(person: SeedPerson) -> dict:
    """The `books` fields a seed sets. Dates are added on first insert only, so the shelf order holds on reruns."""
    book_id = book_id_of(person.key)
    return {
        "_id": book_id,
        "author_id": f"{PLACEHOLDER_PREFIX}{book_id}",
        "author_name": person.full_name,
        "title": person.title,
        "cover_style": WHITE_COVER,
        "design": person.design,
        "blurb": person.blurb,
        "chapters": [
            {
                "id": f"{book_id}-{number}",
                "title": chapter.title,
                "text": chapter.text,
                "quotes": chapter.quotes,
            }
            for number, chapter in enumerate(person.chapters, start=1)
        ],
        "copies": DEFAULT_COPIES,
        "status": "on_shelf",
        "is_sample": False,
        "unclaimed": True,
        "unclaimed_key": person.key,
    }


@dataclass
class Loaded:
    people: list[SeedPerson] = field(default_factory=list)
    # "file: problem", one per problem found. Nothing is written while there are any.
    problems: list[str] = field(default_factory=list)


def load_folder(folder: Path) -> Loaded:
    """Read and validate every *.json file in the folder."""
    loaded = Loaded()
    files = sorted(folder.glob("*.json"))
    if not files:
        loaded.problems.append(f"{folder}: no .json files")
    for path in files:
        try:
            loaded.people.append(SeedPerson.model_validate(json.loads(path.read_text(encoding="utf-8"))))
        except json.JSONDecodeError as error:
            loaded.problems.append(f"{path.name}: not valid JSON ({error.msg}, line {error.lineno})")
        except ValidationError as error:
            for problem in error.errors():
                where = ".".join(str(part) for part in problem["loc"]) or "file"
                loaded.problems.append(f"{path.name}: {where}: {problem['msg']}")
    for label, values in (
        ("key", [person.key for person in loaded.people]),
        ("email", [person.email for person in loaded.people]),
    ):
        for value in {value for value in values if values.count(value) > 1}:
            loaded.problems.append(
                f"the {label} {mask(value) if label == 'email' else value} is in more than one file"
            )
    return loaded


def mask(email: str) -> str:
    """An address as the dry run prints it: enough to recognise, not to copy."""
    name, _, domain = email.partition("@")
    return f"{name[:1]}***@{domain}"


async def check_against_database(database: AsyncDatabase, people: list[SeedPerson]) -> list[str]:
    """Problems only the database can show: an address already used for someone else's unclaimed book, an
    address that already has an account (that person should get their own interview, not this book), or a key
    whose book was claimed since."""
    problems = []
    claimed = await claimed_emails(database, [person.email for person in people])
    for person in people:
        book_id = book_id_of(person.key)
        if claimed.get(person.email, book_id) != book_id:
            problems.append(f"{person.key}: {mask(person.email)} is already on another unclaimed book")
        if await user_id_by_email(database, person.email):
            problems.append(f"{person.key}: {mask(person.email)} already has a Trove account")
        existing = await database.books.find_one({"_id": book_id}, {"unclaimed": 1})
        if existing is not None and not existing.get("unclaimed"):
            problems.append(f"{person.key}: this book has been claimed; seeding won't change it")
    return problems


async def plan(database: AsyncDatabase, people: list[SeedPerson]) -> list[str]:
    """One line per person: what a write would do."""
    lines = []
    for person in people:
        exists = await database.books.find_one({"_id": book_id_of(person.key)}, {"_id": 1})
        verb = "update" if exists else "add"
        lines.append(
            f'{verb:6} {person.key}: {person.full_name}, "{person.title}" ({len(person.chapters)} chapters, '
            f"{person.design}), claim email {mask(person.email)}"
        )
    return lines


async def seed(database: AsyncDatabase, people: list[SeedPerson]) -> list[dict]:
    """Add or refresh each person's book and claim record. Returns the books as written."""
    now = datetime.now(UTC)
    written = []
    for person in people:
        document = book_document(person)
        book_id = document.pop("_id")
        await database.books.update_one(
            {"_id": book_id},
            {
                "$set": {**document, "updated_at": now},
                "$setOnInsert": {"published_at": now, "created_at": now},
            },
            upsert=True,
        )
        await save_claim(database, book_id=book_id, key=person.key, email=person.email, source=person.source)
        written.append(await database.books.find_one({"_id": book_id}))
    return written


async def seeded_book_ids(database: AsyncDatabase) -> list[str]:
    """Every book this seeder added that is still unclaimed."""
    found = database.books.find({"unclaimed": True, "unclaimed_key": {"$exists": True}}, {"_id": 1})
    return [book["_id"] async for book in found]


async def remove_seeded(database: AsyncDatabase) -> int:
    """Delete what the seeder added and nothing else: its unclaimed books, their claim records, and the
    Librarian's tags and weekly picks for them."""
    # Imported here because discovery imports this feature's service.
    from trove.discovery.service import forget_books

    book_ids = await seeded_book_ids(database)
    if not book_ids:
        return 0
    await forget_books(database, book_ids)
    await remove_claims(database, book_ids)
    return (await database.books.delete_many({"_id": {"$in": book_ids}, "unclaimed": True})).deleted_count
