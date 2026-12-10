"""Search facts read from text about a person: their résumé, their own interview answers, or notes on a public
interview (trove/talks). The facts are hidden: found by search, never shown to readers or the author, and the author
can't edit them for now (Josef, 2026-12-09; discovery/facts.py). Nothing read here ever goes into a book.

A member's facts are read once from their résumé, just before its text is deleted (as it always was, when the pool
is written), and from their answers then and after each round of adding. They wait on the interview, under
`search_facts` ({resume: facts, interview: facts}), until there is a book to give them to.
"""

import asyncio
import copy
import logging

from anthropic import transform_schema
from pymongo.asynchronous.database import AsyncDatabase

from trove.ai.client import Claude, text_of
from trove.ai.prompts import load_prompt
from trove.ai.usage import cost_of
from trove.discovery.facts import Facts, upgraded

logger = logging.getLogger(__name__)

FACTS_MODEL = "claude-haiku-5-5"
FACTS_EFFORT = "low"
MAX_TOKENS = 4000


async def read_facts(claude: Claude, text: str, *, kind: str) -> tuple[Facts, float]:
    """The facts `text` plainly states, and what reading it cost. `kind` says what the text is ("a résumé",
    "their interview answers"), so the model reads it right."""
    if not text.strip():
        return Facts(), 0.0
    moved = copy.copy(claude)
    moved.model = FACTS_MODEL
    response = await moved.create(
        max_tokens=MAX_TOKENS,
        system=load_prompt("interview/facts"),
        output_config={
            "effort": FACTS_EFFORT,
            "format": {"type": "json_schema", "schema": transform_schema(Facts)},
        },
        messages=[{"role": "user", "content": f'<text kind="{kind}">\n{text}\n</text>'}],
    )
    return Facts.model_validate_json(text_of(response)), cost_of(FACTS_MODEL, response.usage)


def answers_text(interview: dict) -> str:
    """The member's own answers, without the questions: a question may carry a term only their résumé had, and
    the interview part must be what they said."""
    return "\n".join(
        f"- {turn['answer'].strip()}" for turn in interview.get("turns", []) if turn["answer"].strip()
    )


async def _read(claude: Claude, text: str | None, kind: str) -> dict | None:
    """One part, or None if there was nothing to read or reading failed: facts never hold up a book."""
    if not text or not text.strip():
        return None
    try:
        found, _ = await read_facts(claude, text, kind=kind)
    except Exception:
        logger.warning("Couldn't read search facts from %s", kind, exc_info=True)
        return None
    return found.model_dump(exclude_none=True, exclude_defaults=True)


async def remember(database: AsyncDatabase, claude: Claude, interview: dict, resume_text: str | None) -> None:
    """Read the résumé and the answers before the résumé text goes. A résumé already gone (a second run of the
    same step) leaves the part read the first time."""
    resume, answers = await asyncio.gather(
        _read(claude, resume_text, "a résumé"),
        _read(claude, answers_text(interview), "their interview answers"),
    )
    changes = {f"search_facts.{part}": found for part, found in (("resume", resume), ("interview", answers))}
    changes = {key: value for key, value in changes.items() if value is not None}
    if changes:
        await database.interviews.update_one({"_id": interview["_id"]}, {"$set": changes})


async def share(database: AsyncDatabase, user_id: str) -> None:
    """Give the facts waiting on the member's interview to their book, one source each."""
    # Imported here: discovery imports this feature's service.
    from trove.books import service as books
    from trove.discovery.service import save_search_facts

    interview = await database.interviews.find_one({"user_id": user_id}, {"search_facts": 1})
    book = await books.get_book_of(database, user_id)
    if not interview or not book:
        return
    for source, found in (interview.get("search_facts") or {}).items():
        await save_search_facts(
            database, book["_id"], user_id, Facts.model_validate(upgraded(found)), source=source
        )
    # And what they declared before the interview (city, program, class year), now that there is a book to find.
    from trove.discovery.service import share_declared_facts

    await share_declared_facts(database, user_id)


async def refresh_from_answers(database: AsyncDatabase, claude: Claude, interview: dict) -> None:
    """After a round of adding: the answers again, all of them, so a company named in the new round is found."""
    found = await _read(claude, answers_text(interview), "their interview answers")
    if found is None:
        return
    await database.interviews.update_one(
        {"_id": interview["_id"]}, {"$set": {"search_facts.interview": found}}
    )
    await share(database, interview["user_id"])


async def reread_answers(
    database: AsyncDatabase, claude: Claude, *, dry_run: bool = False
) -> tuple[int, float]:
    """One-off, 2026-12-09: each member with a book has their answers read again under the new rule (what a stranger
    might share with them or look them up for) and given to the book. Their résumés are gone, so the résumé part
    stays as it was read, in the new shape. Returns how many members were read, and what it cost."""
    from trove.books import service as books

    read, spent = 0, 0.0
    async for interview in database.interviews.find(
        {"turns.0": {"$exists": True}}, {"user_id": 1, "turns": 1}
    ):
        text = answers_text(interview)
        if not text or await books.get_book_of(database, interview["user_id"]) is None:
            continue
        read += 1
        if dry_run:
            continue
        found, cost = await read_facts(claude, text, kind="their interview answers")
        spent += cost
        resume = (
            ((await database.interviews.find_one({"_id": interview["_id"]}, {"search_facts": 1})) or {})
            .get("search_facts", {})
            .get("resume")
        )
        changes = {"search_facts.interview": found.model_dump(exclude_none=True, exclude_defaults=True)}
        if resume:
            changes["search_facts.resume"] = upgraded(resume)
        await database.interviews.update_one({"_id": interview["_id"]}, {"$set": changes})
        await share(database, interview["user_id"])
    return read, spent
