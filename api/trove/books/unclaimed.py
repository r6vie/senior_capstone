"""Books made for people who haven't joined Trove yet ("unclaimed" books), seeded from a folder of files.

An unclaimed book reads like any other: it's on the shelf, in the reader, in search and in recommendations, with
the author's full name only. Nobody can check it out until its person claims it (Josef, 2026-12-07); the claim
flow itself isn't built yet. On the `books` document:

    unclaimed      True
    unclaimed_key  the seed file's stable key for the person, so seeding again updates instead of duplicating
    author_id      "unclaimed-<book id>": a placeholder, never a member's id

What we know about the person (their email, and notes for their interview later) goes in a private claim record
owned by auth (`trove.auth.claims`), never on the book.

A person whose book was removed or deleted stays gone for good: seeding skips them (`tombstones.py`) until
`--unforget KEY`.

Run it with `python3 scripts/seed_unclaimed.py <folder>`; see that script for the options. The folder holds one JSON
file per person, in the shape of `unclaimed_example/rosa-delgado.json`:

    key        stable id for the person: lowercase letters, digits and hyphens. Keep it when anything else changes.
    full_name  as the book shows it
    email      optional: for the claim email later; private. Leave it out when we don't have one yet.
    title, blurb
    design     a watercolour cover, "watercolor/<name>" (books/models.py, Design)
    chapters   3 to 5 of {title, text, quotes}: each chapter needs at least one grounding quote, the person's own
               words from their interview material that the chapter rests on. Optionally `contents_line`, the
               line under its title on the contents page (at most 90 characters; books/lines.py writes one).
    source     anything (object, list or text): what we know about them and their material. Private, never served.

And, optionally, what search may find them by:

    ask_me_about  up to 4 short topics (40 characters each) a call can cover, in their words: the Ask me about
                  chips on the author's plate. Searchable.
    about_line    one line about them. Kept on the book; searchable once the book shows it.
    cwru          their CWRU degrees: one or a list of {school, degree, year}, any part known.
    facts         {organizations, fields, city, stage}: companies and organizations they built or worked at, their
                  field ("medtech"), their city, how far their venture got ("idea", "funded" or "sold").
                  With `cwru`, these are the book's search facts (discovery/facts.py): not printed on the book.
    sources       where the book was written from: a list of {name, url, year, kind}, kind one of "interview",
                  "podcast", "talk", "essay" or "article". It becomes the line under the plate, "Written from
                  Emily's 2024 interview with Case Alumnus.", each source's name a link to it.
    source_line   the older, plain form, e.g. "Written from their words in Case Alumnus (2024)", and
    source_url    its source. Kept on the book; the line is served only when there are no `sources`.
    shelf         a partner shelf in the library, by its key in partners.py ("veale"). Kept on the book.

`python -m trove.talks` writes these files from a person's public interview or talk (trove/talks).
"""

import json
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Literal
from uuid import NAMESPACE_URL, uuid5

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    HttpUrl,
    ValidationError,
    field_validator,
    model_validator,
)
from pymongo.asynchronous.database import AsyncDatabase

from trove.auth.claims import claimed_emails, remove_claims, save_claim
from trove.auth.service import active_member_names, user_id_by_email
from trove.books import tombstones
from trove.books.models import (
    DEFAULT_COPIES,
    MAX_BOOK_TITLE,
    MAX_CHAPTER_TEXT,
    MAX_CHAPTER_TITLE,
    MAX_TOPIC,
    MAX_TOPICS,
    Design,
)
from trove.books.partners import PARTNER_SHELVES
from trove.books.service import WHITE_COVER, EditRefused, check_text
from trove.discovery.facts import Facts, School
from trove.interview.engine import MAX_BLURB, MAX_CHAPTERS, MIN_CHAPTERS

PLACEHOLDER_PREFIX = "unclaimed-"
MAX_QUOTE = 600
MAX_ABOUT_LINE = 160
MAX_SOURCE_LINE = 200
MAX_CONTENTS_LINE = 90
Text = Annotated[str, Field(min_length=1)]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class SeedChapter(_Strict):
    title: Text = Field(max_length=MAX_CHAPTER_TITLE)
    text: Text = Field(max_length=MAX_CHAPTER_TEXT)
    # Grounding: every chapter rests on the person's own words, as a real book's chapters do.
    quotes: list[Annotated[str, Field(min_length=1, max_length=MAX_QUOTE)]] = Field(min_length=1)
    contents_line: Annotated[str, Field(min_length=1, max_length=MAX_CONTENTS_LINE)] | None = None


SourceKind = Literal["interview", "podcast", "talk", "essay", "article"]


class SeedSource(_Strict):
    name: Text = Field(max_length=120)
    url: HttpUrl | None = None
    year: int | None = Field(None, ge=1900, le=2100)
    kind: SourceKind = "article"


class SeedFacts(_Strict):
    """What search may find them by, besides their CWRU degrees (discovery/facts.py)."""

    organizations: list[Annotated[str, Field(min_length=1, max_length=120)]] = Field(
        default=[], max_length=12
    )
    fields: list[Annotated[str, Field(min_length=1, max_length=120)]] = Field(default=[], max_length=8)
    city: Annotated[str, Field(min_length=1, max_length=120)] | None = None
    stage: Literal["idea", "funded", "sold"] | None = None


class SeedPerson(_Strict):
    key: str = Field(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$", max_length=80)
    full_name: Text = Field(max_length=120)
    email: EmailStr | None = None
    title: Text = Field(max_length=MAX_BOOK_TITLE)
    blurb: Text = Field(max_length=MAX_BLURB)
    design: Design
    chapters: list[SeedChapter] = Field(min_length=MIN_CHAPTERS, max_length=MAX_CHAPTERS)
    source: object = None
    ask_me_about: list[Annotated[str, Field(min_length=1, max_length=MAX_TOPIC)]] = Field(
        default=[], max_length=MAX_TOPICS
    )
    about_line: Annotated[str, Field(min_length=1, max_length=MAX_ABOUT_LINE)] | None = None
    cwru: list[School] = []
    facts: SeedFacts | None = None
    sources: list[SeedSource] = []
    source_line: Annotated[str, Field(min_length=1, max_length=MAX_SOURCE_LINE)] | None = None
    source_url: HttpUrl | None = None
    # The partner shelf the book stands on in the library, by its key in partners.py (e.g. "veale"), or none.
    shelf: str | None = None

    @field_validator("shelf")
    @classmethod
    def known_shelf(cls, value: str | None) -> str | None:
        if value is not None and value not in PARTNER_SHELVES:
            raise ValueError(
                f"Unknown shelf {value!r}: the shelves are {', '.join(sorted(PARTNER_SHELVES))}."
            )
        return value

    @field_validator("cwru", mode="before")
    @classmethod
    def one_or_more(cls, value: object) -> object:
        return [value] if isinstance(value, dict) else value

    @field_validator("email")
    @classmethod
    def lowercase(cls, value: str | None) -> str | None:
        return value.lower() if value else None

    @model_validator(mode="after")
    def no_contact_details(self) -> "SeedPerson":
        # The same rule as a member's own edits: contact details are shared only on an accepted checkout.
        try:
            check_text(
                self.title,
                self.blurb,
                self.about_line or "",
                self.source_line or "",
                *self.ask_me_about,
                *(text for chapter in self.chapters for text in (chapter.title, chapter.text)),
                *(chapter.contents_line or "" for chapter in self.chapters),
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
                **({"contents_line": chapter.contents_line} if chapter.contents_line else {}),
            }
            for number, chapter in enumerate(person.chapters, start=1)
        ],
        "copies": DEFAULT_COPIES,
        "status": "on_shelf",
        "is_sample": False,
        "unclaimed": True,
        "unclaimed_key": person.key,
        "ask_me_about": person.ask_me_about,
        "about_line": person.about_line,
        "source_note": source_note(person),
        "author_cwru": author_cwru(person),
        # The plain form the note replaced, kept as written.
        "source_line": person.source_line,
        "source_url": str(person.source_url) if person.source_url else None,
        "shelf": person.shelf,
    }


_PHRASES = {
    "interview": "interview with",
    "podcast": "interview on",
    "talk": "talk for",
    "essay": "essay in",
}


def _linkable(source: SeedSource) -> tuple[str, str | None]:
    """The name a source is shown by, and its link. A name that reads as a web address ("arilewis.com") would be a
    way to reach the person before a checkout, so it's shown plainly as "a web publication", without a link."""
    try:
        check_text(source.name)
    except EditRefused:
        return "a web publication", None
    return source.name, str(source.url) if source.url else None


def _joined(parts: list[dict]) -> list[dict]:
    """Neighbouring plain parts read as one."""
    joined: list[dict] = []
    for part in parts:
        if joined and part.get("url") is None and joined[-1].get("url") is None:
            joined[-1] = {"text": joined[-1]["text"] + part["text"]}
        else:
            joined.append(part)
    return joined


def source_note(person: SeedPerson) -> list[dict] | None:
    """The line under an unclaimed book's plate, as parts the page joins: "Written from Emily's 2024 interview with
    [Case Alumnus]." Built here, from the seed's facts, so none of it is the model's. The first name, because the
    sources never say how a person wants to be referred to, and a name needs no pronoun."""
    if not person.sources:
        return [{"text": person.source_line}] if person.source_line else None
    first = person.full_name.split()[0]
    if len(person.sources) == 1:
        source = person.sources[0]
        name, url = _linkable(source)
        year = f"{source.year} " if source.year else ""
        if source.kind in _PHRASES:
            lead, tail = f"Written from {first}\u2019s {year}{_PHRASES[source.kind]} ", "."
        else:
            lead, tail = (
                f"Written from {first}\u2019s words in ",
                f" ({source.year})." if source.year else ".",
            )
        return _joined([{"text": lead}, {"text": name, "url": url}, {"text": tail}])
    # Several: each publication once, with its years. "Written from Emily's words in A (2022, 2023) and B."
    grouped: dict[str, tuple[str | None, list[int]]] = {}
    for source in person.sources:
        name, url = _linkable(source)
        _url, years = grouped.setdefault(name, (url, []))
        if source.year and source.year not in years:
            years.append(source.year)
    parts: list[dict] = [{"text": f"Written from {first}\u2019s words in "}]
    for n, (name, (url, years)) in enumerate(grouped.items()):
        if n:
            parts.append({"text": " and " if n == len(grouped) - 1 else ", "})
        parts.append({"text": name, "url": url})
        if years:
            parts.append({"text": f" ({', '.join(map(str, sorted(years)))})"})
    parts.append({"text": "."})
    return _joined(parts)


def author_cwru(person: SeedPerson) -> dict | None:
    """The plate's CWRU line from the seed's degrees, with no tick: found, not verified (Josef, 2026-12-09: facts may
    be shown). "PhD, Weatherhead School of Management · 2026"; two degrees are joined with "; "."""
    lines = []
    for school in person.cwru:
        what = school.program or ", ".join(part for part in (school.degree, school.school) if part)
        line = " \u00b7 ".join(str(part) for part in (what, school.year) if part)
        if line and line not in lines:
            lines.append(line)
    return {"line": "; ".join(lines), "verified": False} if lines else None


def search_facts_of(person: SeedPerson) -> Facts:
    found = person.facts or SeedFacts()
    return Facts(
        organizations=found.organizations,
        fields=found.fields,
        schools=person.cwru,
        city=found.city,
        stage=found.stage,
    )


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
        ("email", [person.email for person in loaded.people if person.email]),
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
    address that already has an account (that person should get their own interview, not this book). People
    skipped anyway (a book claimed since, or removed for good) are not checked."""
    problems = []
    passed_over = await skipped(database, people)
    # Without an address there is nothing to clash, so only people with one are checked.
    people = [person for person in people if person.key not in passed_over and person.email]
    claimed = await claimed_emails(database, [person.email for person in people])
    for person in people:
        book_id = book_id_of(person.key)
        if claimed.get(person.email, book_id) != book_id:
            problems.append(f"{person.key}: {mask(person.email)} is already on another unclaimed book")
        if await user_id_by_email(database, person.email):
            problems.append(f"{person.key}: {mask(person.email)} already has a Trove account")
    return problems


async def claimed_since(database: AsyncDatabase, people: list[SeedPerson]) -> set[str]:
    """The people here whose book is now its member's own. Seeding never touches it again."""
    keys = {book_id_of(person.key): person.key for person in people}
    found = database.books.find({"_id": {"$in": list(keys)}, "unclaimed": {"$ne": True}}, {"_id": 1})
    return {keys[book["_id"]] async for book in found}


async def skipped(database: AsyncDatabase, people: list[SeedPerson]) -> dict[str, str]:
    """The people a seed passes over, as {key: why}: removed or deleted for good, or claimed."""
    return {
        **{key: "claimed" for key in await claimed_since(database, people)},
        **await forgotten(database, people),
    }


async def forgotten(database: AsyncDatabase, people: list[SeedPerson]) -> dict[str, str]:
    """The people here whose book was removed or deleted for good, as {key: reason}."""
    stones = await tombstones.buried(database, [book_id_of(person.key) for person in people])
    return {
        person.key: stones[book_id_of(person.key)] for person in people if book_id_of(person.key) in stones
    }


GONE_BECAUSE = {"removed": "removed with --remove", "deleted": "deleted with its member's account"}


async def plan(database: AsyncDatabase, people: list[SeedPerson]) -> list[str]:
    """One line per person: what a write would do."""
    lines = []
    gone = await skipped(database, people)
    for person in people:
        if gone.get(person.key) == "claimed":
            lines.append(
                f"skip   {person.key}: {person.full_name} has claimed this book; seeding won't change it"
            )
            continue
        if reason := gone.get(person.key):
            lines.append(
                f"skip   {person.key}: {person.full_name} was {GONE_BECAUSE.get(reason, reason)} and stays gone "
                f"(--unforget {person.key} allows it again)"
            )
            continue
        exists = await database.books.find_one({"_id": book_id_of(person.key)}, {"_id": 1})
        verb = "update" if exists else "add"
        lines.append(
            f'{verb:6} {person.key}: {person.full_name}, "{person.title}" ({plural(len(person.chapters), "chapter")}, '
            f"{person.design}), "
            + (f"claim email {mask(person.email)}" if person.email else "no claim email yet")
        )
    return lines


def plural(count: int, word: str) -> str:
    """ "1 book", "2 books"."""
    return f"{count} {word}{'' if count == 1 else 's'}"


def _words(chapter: dict | None) -> tuple | None:
    return (chapter["title"], chapter["text"]) if chapter else None


async def seed(database: AsyncDatabase, people: list[SeedPerson]) -> list[dict]:
    """Add or refresh each person's book and claim record, skipping anyone deleted for good and any book claimed
    since. Returns the books as written."""
    now = datetime.now(UTC)
    written = []
    # Imported here because discovery imports this feature's service.
    from trove.discovery.service import forget_chapters, save_search_facts

    gone = await skipped(database, people)
    for person in [person for person in people if person.key not in gone]:
        document = book_document(person)
        book_id = document.pop("_id")
        # Chapter ids are positions, so a chapter that is gone or rewritten keeps tags for text it no longer has.
        before = await database.books.find_one({"_id": book_id}, {"chapters": 1})
        now_written = {chapter["id"]: chapter for chapter in document["chapters"]}
        if stale := [
            chapter["id"]
            for chapter in (before or {}).get("chapters", [])
            if _words(chapter) != _words(now_written.get(chapter["id"]))
        ]:
            await forget_chapters(database, stale)
        await database.books.update_one(
            {"_id": book_id},
            {
                "$set": {**document, "updated_at": now},
                "$setOnInsert": {"published_at": now, "created_at": now},
            },
            upsert=True,
        )
        await save_claim(database, book_id=book_id, key=person.key, email=person.email, source=person.source)
        await save_search_facts(
            database, book_id, document["author_id"], search_facts_of(person), source="seed"
        )
        written.append(await database.books.find_one({"_id": book_id}))
    return written


async def seeded_books(database: AsyncDatabase) -> list[dict]:
    """Every book this seeder added that is still unclaimed: id, key, title and name."""
    found = database.books.find(
        {"unclaimed": True, "unclaimed_key": {"$exists": True}},
        {"unclaimed_key": 1, "title": 1, "author_name": 1},
    )
    return await found.to_list()


async def seeded_book_ids(database: AsyncDatabase) -> list[str]:
    return [book["_id"] for book in await seeded_books(database)]


async def without_files(database: AsyncDatabase, people: list[SeedPerson]) -> list[str]:
    """Seeded books whose person has no file in the folder any more. Seeding leaves them alone; the dry run lists
    them so a person taken out of the folder is removed on purpose (`--remove KEY`), not forgotten on the shelf."""
    keys = {person.key for person in people}
    return [
        f'{book["unclaimed_key"]}: {book["author_name"]}, "{book["title"]}" has no file here '
        f"(--remove {book['unclaimed_key']} takes it off the shelf)"
        for book in sorted(await seeded_books(database), key=lambda book: book["unclaimed_key"])
        if book["unclaimed_key"] not in keys
    ]


def _name_key(name: str) -> str:
    """A name compared loosely: no accents, case or punctuation, so "Zoë Ångström-Núñez" meets "zoe angstrom nunez"."""
    plain = "".join(c for c in unicodedata.normalize("NFKD", name) if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^\w\s]", " ", plain.casefold()).split())


async def name_warnings(database: AsyncDatabase, people: list[SeedPerson]) -> list[str]:
    """People whose full name is already a member's or another book's author's. Often the same person under another
    address, who should get their own interview rather than this book; but it may be a namesake, so this only
    warns. What happens when a seeded person joins is not decided yet."""
    members = {_name_key(name) for name in await active_member_names(database)}
    authors: dict[str, set[str]] = {}
    async for book in database.books.find({}, {"author_name": 1}):
        authors.setdefault(_name_key(book.get("author_name") or ""), set()).add(book["_id"])
    in_folder = [_name_key(person.full_name) for person in people]
    warnings = []
    for person, name in zip(people, in_folder, strict=True):
        if not name:
            continue
        if name in members:
            warnings.append(f"{person.key}: a member is already called {person.full_name}")
        elif authors.get(name, set()) - {book_id_of(person.key)}:
            warnings.append(f"{person.key}: a book on Trove is already by {person.full_name}")
        if in_folder.count(name) > 1:
            warnings.append(f"{person.key}: another file here is also {person.full_name}")
    return warnings


async def remove_seeded(database: AsyncDatabase, keys: list[str] | None = None) -> list[str]:
    """Delete what the seeder added and nothing else: its unclaimed books, their claim records, and the
    Librarian's tags and weekly picks for them. With `keys`, only those people's. Each is remembered as removed, so
    a reseed never brings it back. Returns the keys removed."""
    # Imported here because discovery imports this feature's service.
    from trove.discovery.service import forget_books

    books = [book for book in await seeded_books(database) if keys is None or book["unclaimed_key"] in keys]
    if not books:
        return []
    book_ids = [book["_id"] for book in books]
    # First, so a failure part-way can't leave a removed book free to be reseeded.
    await tombstones.bury(database, book_ids, "removed")
    await forget_books(database, book_ids)
    await remove_claims(database, book_ids)
    await database.books.delete_many({"_id": {"$in": book_ids}, "unclaimed": True})
    return sorted(book["unclaimed_key"] for book in books)


async def unforget(database: AsyncDatabase, keys: list[str]) -> list[str]:
    """Let these people be seeded again. Returns the keys that had been deleted for good."""
    stones = await tombstones.buried(database, [book_id_of(key) for key in keys])
    lifted = [key for key in keys if book_id_of(key) in stones]
    await tombstones.unbury(database, [book_id_of(key) for key in lifted])
    return sorted(lifted)
