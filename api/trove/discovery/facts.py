"""Search facts: what an author has told the library that members may find them by, but never see
(docs/design/smart-search.md, "Search facts").

The demo has to find a person by the company they built, their field, where and when they studied at CWRU, their
city and how far their venture got (Josef, 2026-12-09). A book's own words say some of that only by chance, so each
book may carry a private record of it. Like the employers rule of 2026-12-06 ("not tags but searchable"), these are
the author's own facts, meant to be found: the word match (instant.py) matches them, and the Librarian reads them to
know whose book a member is looking for, but no reader is ever shown one, and a line the Librarian writes that
would repeat one is dropped (ask.py).

Filled from the seed file for a book whose person hasn't joined yet (books/unclaimed.py); a member's own come from
what they declare, later. Stored in `search_facts`, one document per book:
{_id: book id, author_id, source: "seed" | "member", facts: {...}, updated_at}.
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
    """One degree, or a stretch of study: any part may be unknown."""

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
        found += [school.get("school") or "", school.get("degree") or "", CWRU_WORDS]
        if graduated := school.get("year"):
            found.append(f"{graduated} class of {graduated} {graduated % 100:02d}")
            found.append("alumni" if graduated <= year else "student")
    if facts.get("city"):
        found.append(facts["city"])
    if facts.get("stage"):
        found.append(STAGE_WORDS[facts["stage"]])
    return " ; ".join(f for f in found if f)


def described(facts: dict) -> str:
    """The facts as the Librarian reads them, in one line."""
    parts = []
    for school in facts.get("schools", []):
        studied = ", ".join(
            str(p) for p in (school.get("school"), school.get("degree"), school.get("year")) if p
        )
        if studied:
            parts.append(f"studied at CWRU: {studied}")
    if facts.get("organizations"):
        parts.append("companies and organizations: " + ", ".join(facts["organizations"]))
    if facts.get("fields"):
        parts.append("field: " + ", ".join(facts["fields"]))
    if facts.get("city"):
        parts.append(f"city: {facts['city']}")
    if facts.get("stage"):
        parts.append(f"their venture: {facts['stage']}")
    return "; ".join(parts)


async def save(
    database: AsyncDatabase, book_id: str, author_id: str, facts: Facts, *, source: Literal["seed", "member"]
) -> None:
    """Keep a book's facts, replacing any it had. Empty facts remove the record."""
    stored = facts.model_dump(exclude_none=True, exclude_defaults=True)
    if not stored:
        await database.search_facts.delete_one({"_id": book_id})
        return
    await database.search_facts.replace_one(
        {"_id": book_id},
        {
            "_id": book_id,
            "author_id": author_id,
            "source": source,
            "facts": stored,
            "updated_at": datetime.now(UTC),
        },
        upsert=True,
    )


async def load(database: AsyncDatabase, book_ids: list[str]) -> dict[str, dict]:
    """{book id: facts} for the books that have any."""
    return {
        stored["_id"]: stored["facts"]
        async for stored in database.search_facts.find({"_id": {"$in": book_ids}}, {"facts": 1})
    }
