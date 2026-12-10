"""A written book as a `scripts/seed_unclaimed.py` file (trove.books.unclaimed.SeedPerson)."""

from hashlib import sha256
from typing import get_args

from trove.books.models import Design
from trove.books.service import EditRefused, check_text
from trove.books.unclaimed import SeedPerson
from trove.talks.sources import Material
from trove.talks.writer import TalkBook

DESIGNS = get_args(Design)


def source_line(material: Material) -> str | None:
    """ "Written from their words in Case Alumnus (2024)", in code so nothing in it is the model's. "Their" because
    a source never tells us how a person wants to be referred to."""
    # One entry a publication, its years together: "Case Alumnus (2022, 2023)".
    years: dict[str, list[int]] = {}
    for source in material.sources:
        if source.publication:
            found = years.setdefault(_unlinked(source.publication), [])
            if source.year and source.year not in found:
                found.append(source.year)
    named = [
        f"{name} ({', '.join(map(str, sorted(found)))})" if found else name for name, found in years.items()
    ]
    if not named:
        return None
    joined = named[0] if len(named) == 1 else ", ".join(named[:-1]) + " and " + named[-1]
    return f"Written from their words in {joined}"


def _unlinked(publication: str) -> str:
    """A web address is a way to reach someone, which a book never carries before a checkout, so the source line
    can't name "arilewis.com blog" or even "Technical.ly". The same test as the book's own contact check."""
    try:
        check_text(publication)
    except EditRefused:
        return "a web publication"
    return publication


def kind_of(source) -> str:
    """The seed's kind of source (books/unclaimed.py, SeedSource), from the notes' Type and publication."""
    said = f"{source.kind} {source.publication}".casefold()
    if "talk" in said:
        return "talk"
    if "podcast" in said:
        return "podcast"
    if "essay" in said:
        return "essay"
    if any(word in said for word in ("q&a", "interview", "transcript")):
        return "interview"
    return "article"


def sources_of(material: Material, book: TalkBook | None = None) -> list[dict]:
    """Each source with a publication, for the line under the plate, the one the book's quotes draw on most first."""
    drawn = [0] * len(material.sources)
    for chapter in book.chapters if book else []:
        for quote in chapter.quotes:
            if (home := material.find(quote)) is not None and 0 <= material.passages[home].source < len(
                drawn
            ):
                drawn[material.passages[home].source] += 1
    order = sorted(range(len(material.sources)), key=lambda n: -drawn[n])
    return [
        {
            "name": material.sources[n].publication,
            "url": material.sources[n].url,
            "year": material.sources[n].year,
            "kind": kind_of(material.sources[n]),
        }
        for n in order
        if material.sources[n].publication
    ]


def design_for(key: str) -> str:
    """A cover picked from the key, so a rerun keeps it. Anyone may change it once the book is claimed."""
    return DESIGNS[int(sha256(key.encode()).hexdigest(), 16) % len(DESIGNS)]


def seed_file(material: Material, book: TalkBook) -> dict:
    """The seed file for this book, validated as the seeder will validate it."""
    person = SeedPerson(
        key=material.key,
        full_name=material.full_name,
        title=book.title,
        blurb=book.blurb,
        design=design_for(material.key),
        chapters=[
            chapter.model_dump() | ({"contents_line": line} if line else {})
            for chapter, line in zip(
                book.chapters, book.contents_lines or [None] * len(book.chapters), strict=True
            )
        ],
        about_line=book.about_line,
        ask_me_about=book.ask_me_about or [],
        cwru=[school.model_dump(exclude_none=True) for school in book.facts.schools],
        facts=book.facts.model_dump(exclude={"schools"}, exclude_none=True) or None,
        sources=sources_of(material, book),
        source_line=source_line(material),
        source_url=next((source.url for source in material.sources if source.url), None),
        source={
            "written_from": [source.model_dump() for source in material.sources],
            "cwru_stated": material.cwru_stated,
            "passages": len(material.passages),
        },
    )
    return person.model_dump(mode="json", exclude_none=True)
