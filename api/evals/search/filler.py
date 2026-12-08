"""A large shelf for the search eval: the alumni shelf plus about 260 invented alumni books, so search is measured
at the size the real alumni books may reach (docs/design/smart-search.md, "When the shelf outgrows one call").

The filler books are written once by Haiku from a list of invented lives and kept in evals/out/search/filler.json
(git-ignored); later runs reuse them. Writing them costs about $0.20. None of them founded a medical or health
company or mentions lassi, so the acceptance cases keep one right answer.

    uv run python -m evals.search --large            # writes the filler first if it isn't there yet
"""

import asyncio
import json
import random
from datetime import UTC, datetime, timedelta

from anthropic import transform_schema
from pydantic import BaseModel, Field

from evals.run import OUT_DIR
from trove.ai.client import get_claude, text_of
from trove.books.unclaimed import SeedPerson, book_document

from . import alumni

PATH = OUT_DIR / "search" / "filler.json"
BOOKS = 260
PER_CALL = 10
MODEL = "claude-haiku-5-5"

CAREERS = """civil engineer at a transit agency; high school chemistry teacher; corporate lawyer; museum curator;
software engineer at a bank; hospital pharmacist; environmental consultant; journalist at a city paper; actuary;
architect; nonprofit director for housing; electrical engineer at a utility; patent attorney; physical therapist;
investment banker; data scientist at a retailer; city council staffer; airline pilot; materials scientist at a steel
maker; librarian; speech pathologist; venture capital associate; urban farmer; game designer; orchestra violinist;
veterinarian; firefighter; supply chain manager at a car parts maker; marketing director at a sports team; police
detective; mechanical engineer at an HVAC company; professor of history; ESL teacher abroad; chef who owns a diner;
real estate developer; union organizer; Peace Corps volunteer turned diplomat; cybersecurity analyst; graphic
designer; wine importer; structural engineer; social worker; insurance underwriter; radio producer; biologist at a
zoo; UX researcher; tax accountant; brewery owner; pastor; HR manager at a manufacturer; economist at a central bank;
geologist at an oil company; film editor; textile designer; startup founder of a logistics app; founder of an
edtech company; founder of a coffee roastery; founder of a robotics startup for warehouses; founder of a climate
software company; quality engineer at an aerospace supplier; public school principal; translator; park ranger;
optometrist; clinical psychologist; sports physiologist; dietitian""".replace("\n", " ").split("; ")

SIDES = """marathon running; birdwatching; woodworking; quilting; salsa dancing; amateur astronomy; fly fishing;
competitive chess; community theatre; sailing on Lake Erie; homebrewing beer; restoring old radios; volunteer
firefighting; baking bread; growing tomatoes; playing the cello; collecting vinyl; coaching youth soccer; ice
hockey; learning Mandarin; painting murals; rock climbing; caring for a parent; raising three kids; running a book
club; photography; knitting; triathlons; cycling across Ohio; Bollywood dance; making pierogi; fostering dogs;
writing poetry; chess problems; tennis; cooking Ethiopian food; ham radio; pottery; speedcubing""".replace(
    "\n", " "
).split("; ")


class _Chapter(BaseModel):
    title: str
    text: str = Field(description="First person, 400 to 1000 characters.")
    quote: str = Field(description="One sentence from the text, the author's own words.")


class _Person(BaseModel):
    full_name: str
    title: str
    blurb: str
    chapters: list[_Chapter]


class _Batch(BaseModel):
    people: list[_Person]


INSTRUCTIONS = """Invent {n} CWRU alumni, one for each life below, and write the book each would have after a
career interview: a title, a one-sentence blurb, and 3 to 5 chapters in the first person, each 400 to 1000
characters, about specific decisions, problems and things they figured out. Give each person a side life too (the
second part of each line), mentioned in one chapter as a detail, the way real interviews wander. Invented names from
many backgrounds. Never: anyone who founded a medical, health or biotech company; lassi; real people's names.

{lives}"""


async def _batch(claude, lives: list[str]) -> list[dict]:
    reply = await claude.create(
        model=MODEL,
        max_tokens=16000,
        thinking={"type": "disabled"},
        output_config={
            "effort": "low",
            "format": {"type": "json_schema", "schema": transform_schema(_Batch)},
        },
        messages=[
            {
                "role": "user",
                "content": INSTRUCTIONS.format(n=len(lives), lives="\n".join(f"- {life}" for life in lives)),
            }
        ],
    )
    return [person.model_dump() for person in _Batch.model_validate_json(text_of(reply)).people]


async def write() -> list[dict]:
    random.seed(7)
    lives = [f"{random.choice(CAREERS)}, and {random.choice(SIDES)}" for _ in range(BOOKS)]
    claude = get_claude()
    batches = [lives[i : i + PER_CALL] for i in range(0, len(lives), PER_CALL)]
    people: list[dict] = []
    for start in range(0, len(batches), 8):
        for found in await asyncio.gather(*(_batch(claude, b) for b in batches[start : start + 8])):
            people += found
        print(f"Filler: {len(people)} books", flush=True)
    PATH.parent.mkdir(parents=True, exist_ok=True)
    PATH.write_text(json.dumps(people, ensure_ascii=False, indent=1), encoding="utf-8")
    return people


async def books() -> list[dict]:
    """The alumni shelf, then the filler books as the seeder would store them. Filler a seed would refuse (too few
    chapters, a chapter too long) is left out."""
    people = json.loads(PATH.read_text(encoding="utf-8")) if PATH.exists() else await write()
    now = datetime.now(UTC)
    shelf = alumni.books(now)
    for index, person in enumerate(people):
        try:
            seed = SeedPerson.model_validate(
                {
                    "key": f"filler-{index}",
                    "full_name": person["full_name"],
                    "email": f"filler-{index}@example.com",
                    "title": person["title"],
                    "blurb": person["blurb"],
                    "design": "watercolor/lake",
                    "chapters": [
                        {"title": c["title"], "text": c["text"], "quotes": [c["quote"]]}
                        for c in person["chapters"]
                    ],
                }
            )
        except ValueError:
            continue
        document = book_document(seed)
        document["published_at"] = document["created_at"] = now - timedelta(days=2, hours=index)
        document["updated_at"] = now
        shelf.append(document)
    return shelf
