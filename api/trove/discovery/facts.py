"""Search facts: what an author has told the library that members may find them by. Not printed on the book; the
Librarian may say them (docs/design/smart-search.md, "Search facts").

What is kept (Josef, 2026-12-09, "Yes let's adopt this rule"): something the member shared about themselves that a
stranger might have in common with them, or might look them up because of: a reason to reach out, or common ground
to open with. Each is a short phrase of a kind (`KINDS`): a place, a school, an organization, an activity, a
milestone, a field. CWRU degrees stay structured, for "class of 2015". Contact details never: they are revealed only
on an accepted checkout. A book's own words say some of that only by chance, so each
book may carry a private record of it. Like the employers rule of 2026-12-06 ("not tags but searchable"), these are
the author's own facts, meant to be found: the word match (instant.py) matches them, and the Librarian reads them to
know whose book a member is looking for and may say one as why a book fits. They aren't printed on the book.

Filled from the seed file for a book whose person hasn't joined yet (books/unclaimed.py); a member's own come from
what they declare and from their résumé, later. The author doesn't see them, for now (Josef,
2026-12-09). Stored in `search_facts`, one document per book: {_id: book id, author_id, by: {source: facts},
updated_at}, one part per source (`SOURCES`), merged when read.
"""

import re
from datetime import UTC, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pymongo.asynchronous.database import AsyncDatabase

Name = Annotated[str, Field(min_length=1, max_length=120)]
Kind = Literal["place", "school", "organization", "activity", "milestone", "field"]
KINDS: tuple[str, ...] = ("place", "school", "organization", "activity", "milestone", "field")

# A CWRU degree is what makes someone an alumnus; a year still to come, a student.
CWRU_WORDS = "cwru case western reserve"
# Contact details are revealed only on an accepted checkout, so never kept as a fact to be found by.
_CONTACT = re.compile(r"@|https?://|www\.|\.(com|org|net|io|edu)\b|\+?\d[\d ().-]{7,}\d", re.I)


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


class Phrase(_Strict):
    """One thing the member shared about themselves that a stranger might have in common with them, or look them up
    for, as they'd say it: "Varsity swimming", "Sold Quellwater Medical to Stryker", "Grew up in Akron"."""

    kind: Kind
    text: Annotated[str, Field(min_length=1, max_length=80)]


class Facts(_Strict):
    # CWRU study stays structured: members search for "class of 2015" and "Weatherhead".
    schools: list[School] = Field(
        default=[], max_length=4, description="their CWRU degrees or study, CWRU only"
    )
    phrases: list[Phrase] = Field(default=[], max_length=24)

    @field_validator("phrases")
    @classmethod
    def _no_contact_details(cls, phrases: list[Phrase]) -> list[Phrase]:
        return [phrase for phrase in phrases if not _CONTACT.search(phrase.text)]


def upgraded(part: dict) -> dict:
    """A part stored in the first shape (organizations, fields, city, stage; until 2026-12-09) in this one."""
    if not any(name in part for name in ("organizations", "fields", "city", "stage")):
        return part
    phrases = [{"kind": "organization", "text": name} for name in part.get("organizations", [])]
    phrases += [{"kind": "field", "text": name[:1].upper() + name[1:]} for name in part.get("fields", [])]
    if part.get("city"):
        phrases.append({"kind": "place", "text": part["city"]})
    if part.get("stage"):
        phrases.append({"kind": "milestone", "text": _STAGE_PHRASES[part["stage"]]})
    found = {"schools": part["schools"]} if part.get("schools") else {}
    return {**found, "phrases": [*part.get("phrases", []), *phrases]}


_STAGE_PHRASES = {
    "idea": "Working on an early-stage venture",
    "funded": "Raised money for their venture",
    "sold": "Sold their venture",
}


def words(facts: dict, *, year: int | None = None) -> str:
    """The facts as the word match reads them: every name, each class year in the ways it's said ("2009", "class
    of 2009", "09"), alumni or student, and the venture's stage in plain words."""
    year = year or datetime.now(UTC).year
    found = [phrase["text"] for phrase in facts.get("phrases", [])]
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
    return " ; ".join(f for f in found if f)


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
    found += [(phrase["text"], phrase["text"]) for phrase in facts.get("phrases", [])]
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
    for kind in KINDS:
        if said := [p["text"] for p in facts.get("phrases", []) if p["kind"] == kind]:
            parts.append(f"{kind}: " + ", ".join(said))
    return "; ".join(parts)


# Where a book's facts come from. Each source keeps its own part of the record, so one never overwrites another;
# where two give one city or stage, the earlier source here wins: what a member declared, then what was read from their
# own interview answers, then what was read from their résumé (Josef, 2026-12-09).
Source = Literal["declared", "interview", "resume", "seed"]
SOURCES: tuple[str, ...] = ("declared", "interview", "resume", "seed")


def merged(by_source: dict[str, dict]) -> dict:
    """One set of facts from every source's, in source order, without repeats (a phrase said again in other case
    is a repeat). A part still in the first shape is read as it would be now."""
    found: dict = {}
    said: set[str] = set()
    for source in SOURCES:
        part = upgraded(by_source.get(source) or {})
        for school in part.get("schools", []):
            if school not in found.setdefault("schools", []):
                found["schools"].append(school)
        for phrase in part.get("phrases", []):
            if (key := phrase["text"].casefold()) not in said:
                said.add(key)
                found.setdefault("phrases", []).append(phrase)
    return {name: value for name, value in found.items() if value}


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


async def upgrade_stored(database: AsyncDatabase, *, dry_run: bool = False) -> int:
    """One-off, 2026-12-09: every stored part in the first shape rewritten as phrases (`upgraded`). Reading already
    does this, so it only tidies. Returns how many books' records changed."""
    changed = 0
    async for stored in database.search_facts.find({}, {"by": 1}):
        updates = {
            f"by.{source}": upgraded(part)
            for source, part in (stored.get("by") or {}).items()
            if upgraded(part) is not part
        }
        if updates:
            changed += 1
            if not dry_run:
                await database.search_facts.update_one({"_id": stored["_id"]}, {"$set": updates})
    return changed
