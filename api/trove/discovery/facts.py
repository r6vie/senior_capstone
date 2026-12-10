"""Search facts: what an author has told the library that members may find them by. Not printed on the book; the
Librarian may say them (docs/design/smart-search.md, "Search facts").

The demo has to find a person by the company they built, their field, where and when they studied at CWRU, their
city and how far their venture got (Josef, 2026-12-09). A book's own words say some of that only by chance, so each
book may carry a private record of it. Like the employers rule of 2026-12-06 ("not tags but searchable"), these are
the author's own facts, meant to be found: the word match (instant.py) matches them, and the Librarian reads them to
know whose book a member is looking for and may say one as why a book fits. They aren't printed on the book.

Filled from the seed file for a book whose person hasn't joined yet (books/unclaimed.py); a member's own come from
what they declare and from their résumé, later. The author doesn't see them, for now (Josef,
2026-12-09). Stored in `search_facts`, one document per book: {_id: book id, author_id, by: {source: facts},
updated_at}, one part per source (`SOURCES`), merged when read.
"""

from datetime import UTC, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field
from pymongo.asynchronous.database import AsyncDatabase

Stage = Literal["idea", "funded", "sold"]
Name = Annotated[str, Field(min_length=1, max_length=120)]

# How far a venture got, in the words a member searches with. "sold" says the plain word as well as the trade's.
STAGE_WORDS: dict[str, str] = {
    "idea": "idea early stage",
    "funded": "funded raised money investment investors",
    "sold": "sold exit acquired acquisition",
}
# A CWRU degree is what makes someone an alumnus; a year still to come, a student.
CWRU_WORDS = "cwru case western reserve"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class School(_Strict):
    """One degree, or a stretch of study: any part may be unknown. A member declares a `program` (degree and field,
    as they'd say it: "MBA", "BS Biomedical Engineering") and a year; a seed may give the school and degree apart."""

    program: Name | None = Field(default=None, description='e.g. "BS Biomedical Engineering"')
    school: Name | None = Field(default=None, description='e.g. "Weatherhead School of Management"')
    degree: Annotated[str, Field(min_length=1, max_length=40)] | None = Field(
        default=None, description='e.g. "MBA", "BS"'
    )
    year: int | None = Field(default=None, ge=1900, le=2100, description="the class year")


class Facts(_Strict):
    organizations: list[Name] = Field(default=[], max_length=12, description="companies, labs, non-profits")
    fields: list[Name] = Field(default=[], max_length=8, description='e.g. "medtech", "biotech"')
    schools: list[School] = Field(default=[], max_length=4)
    city: Name | None = None
    stage: Stage | None = Field(default=None, description="the furthest their venture got")


def words(facts: dict, *, year: int | None = None) -> str:
    """The facts as the word match reads them: every name, each class year in the ways it's said ("2009", "class
    of 2009", "09"), alumni or student, and the venture's stage in plain words."""
    year = year or datetime.now(UTC).year
    found = [*facts.get("organizations", []), *facts.get("fields", [])]
    for school in facts.get("schools", []):
        found += [
            school.get("program") or "",
            school.get("school") or "",
            school.get("degree") or "",
            CWRU_WORDS,
        ]
        if graduated := school.get("year"):
            found.append(f"{graduated} class of {graduated} {graduated % 100:02d}")
            found.append("alumni" if graduated <= year else "student")
    if facts.get("city"):
        found.append(facts["city"])
    if facts.get("stage"):
        found.append(STAGE_WORDS[facts["stage"]])
    return " ; ".join(f for f in found if f)


# A venture's stage as a member reads it in a search result.
STAGE_PHRASES: dict[str, str] = {
    "idea": "Working on an early-stage idea",
    "funded": "Raised money for their venture",
    "sold": "Sold their venture",
}


def phrases(facts: dict) -> list[tuple[str, str]]:
    """Each fact as a short phrase a search result may show in a quote's place ("CWRU class of 2015, BS Biomedical
    Engineering", "Acera Surgical", "Sold their venture"), with the words it is found by, as `words` gives them."""
    found = []
    for school in facts.get("schools", []):
        studied = ", ".join(
            p
            for p in (school.get("program"), school.get("degree"), school.get("school"))
            if p and p != "CWRU"
        )
        year = f"CWRU class of {school['year']}" if school.get("year") else "Studied at CWRU"
        found.append((f"{year}, {studied}" if studied else year, words({"schools": [school]})))
    found += [(name, name) for name in facts.get("organizations", [])]
    # A field is kept as said ("medtech"); shown alone, it starts a line.
    found += [(name[:1].upper() + name[1:], name) for name in facts.get("fields", [])]
    if facts.get("city"):
        found.append((facts["city"], facts["city"]))
    if facts.get("stage"):
        found.append((STAGE_PHRASES[facts["stage"]], STAGE_WORDS[facts["stage"]]))
    return found


def described(facts: dict) -> str:
    """The facts as the Librarian reads them, in one line."""
    parts = []
    for school in facts.get("schools", []):
        # The year as members ask for it, first: a bare year among a school's words was misread as any year.
        studied = ", ".join(
            p
            for p in (school.get("program"), school.get("degree"), school.get("school"))
            if p and p != "CWRU"
        )
        year = f"CWRU class of {school['year']}" if school.get("year") else "studied at CWRU"
        parts.append(f"{year} ({studied})" if studied else year)
    if facts.get("organizations"):
        parts.append("companies and organizations: " + ", ".join(facts["organizations"]))
    if facts.get("fields"):
        parts.append("field: " + ", ".join(facts["fields"]))
    if facts.get("city"):
        parts.append(f"city: {facts['city']}")
    if facts.get("stage"):
        parts.append(f"their venture: {facts['stage']}")
    return "; ".join(parts)


# Where a book's facts come from. Each source keeps its own part of the record, so one never overwrites another;
# where two give one city or stage, the earlier source here wins: what a member declared, then what was read from their
# own interview answers, then what was read from their résumé (Josef, 2026-12-09).
Source = Literal["declared", "interview", "resume", "seed"]
SOURCES: tuple[str, ...] = ("declared", "interview", "resume", "seed")


def merged(by_source: dict[str, dict]) -> dict:
    """One set of facts from every source's: lists joined without repeats, a single value from the first source."""
    found: dict = {}
    for source in SOURCES:
        part = by_source.get(source) or {}
        for name in ("organizations", "fields", "schools"):
            for item in part.get(name, []):
                if item not in found.setdefault(name, []):
                    found[name].append(item)
        for name in ("city", "stage"):
            if part.get(name) and name not in found:
                found[name] = part[name]
    return found


async def save(
    database: AsyncDatabase, book_id: str, author_id: str, facts: Facts, *, source: Source
) -> None:
    """Keep what one source says of a book's facts, replacing what that source said before and leaving the others.
    Empty facts clear that source's part; a record with no part left is removed."""
    stored = facts.model_dump(exclude_none=True, exclude_defaults=True)
    now = datetime.now(UTC)
    if stored:
        await database.search_facts.update_one(
            {"_id": book_id},
            {"$set": {f"by.{source}": stored, "author_id": author_id, "updated_at": now}},
            upsert=True,
        )
        return
    await database.search_facts.update_one({"_id": book_id}, {"$unset": {f"by.{source}": ""}})
    await database.search_facts.delete_one({"_id": book_id, "by": {}})


async def load(database: AsyncDatabase, book_ids: list[str]) -> dict[str, dict]:
    """{book id: facts, every source's merged} for the books that have any."""
    found = {}
    async for stored in database.search_facts.find({"_id": {"$in": book_ids}}, {"by": 1}):
        if facts := merged(stored.get("by") or {}):
            found[stored["_id"]] = facts
    return found
