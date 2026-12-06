"""Ask the Librarian: the retrieval core of the Leaning Shelf with One Question (docs/design/smart-search.md).

A member writes a need. One call to a fast model, with the whole public shelf as a cached block, decides
whether to answer, to ask one question, or to say nothing fits. It then gives up to 3 picks, or the question
with 2 to 4 choices taken from the shelf. The reply is streamed and read as it arrives, so each pick is
checked and sent on the moment its last field closes.

Every pick is checked in code, the way the recommendation's evidence is: the chapter is on the shelf and
isn't the member's own, the sentence it names by number is there (so the quote is the chapter's own, word
for word), no book appears twice, and the line on why guesses no pronouns. A pick that fails is dropped
silently. A choice keeps only books on the shelf. Answers are cached per need, reply and shelf in
`librarian_answers`.

Not wired to a route yet: `librarian` yields the events a route would stream.
"""

import copy
import hashlib
import json
import logging
import re
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Literal

from anthropic import APIError, transform_schema
from pydantic import BaseModel, Field, ValidationError
from pymongo.asynchronous.database import AsyncDatabase

from trove.ai.client import Claude, ClaudeRefused, text_of
from trove.ai.prompts import load_prompt
from trove.ai.usage import BudgetExceeded
from trove.books.service import chapter_text
from trove.discovery import instant
from trove.discovery.service import _normalize

ASK_MODEL = "claude-haiku-5-5"
MAX_PICKS = 3
MAX_OPTIONS = 4
MIN_OPTIONS = 2
MAX_WHY = 160
MAX_HEADING = 110
MAX_QUESTION = 120
MAX_LABEL = 80
MAX_NEED = 300
# The word match shown while the Librarian reads.
INSTANT_BOOKS = 6
ANSWER_DAYS = 7

logger = logging.getLogger(__name__)

# A line must not guess an author's pronouns, and a pick the model itself calls weak isn't one. Chapters are
# in the first person, so a he or she the chapter itself uses is someone else in it (a professor, a father)
# and may stay.
_GENDERED = frozenset(["he", "she", "his", "her", "hers", "him", "himself", "herself"])
_FILLER = re.compile(r"\b(omitted|less relevant|not relevant)\b", re.I)


class _Option(BaseModel):
    label: str = Field(description="One answer to the question, in the member's voice.")
    book_ids: list[str] = Field(description="The 1 to 3 books this answer would bring forward.")


class _Pick(BaseModel):
    chapter_id: str
    fit: Literal["exact", "close", "stretch"] = Field(
        description="exact: the author lived this very situation. close: a near one. stretch: shares a word or mood."
    )
    sentence: int = Field(description="The number of the chapter's sentence that best shows the fit.")
    why: str = Field(description="One short line to the member on why this author fits their need.")


# The fields are in the order they're streamed: the decision first, so the shelf can react to it, then the
# question or the picks. The heading comes last, so the first pick doesn't wait for it.
class _Reply(BaseModel):
    decision: Literal["answer", "ask", "nothing"]
    question: str = Field(description="The one question when asking; otherwise empty.")
    options: list[_Option] = Field(description="2 to 4 answers to the question; otherwise empty.")
    picks: list[_Pick] = Field(description="1 to 3 chapters, each from a different book, best first.")
    heading: str = Field(description="One line for an answer or for nothing; empty when asking.")


class _FollowUp(BaseModel):
    """After the one question: answer or say nothing fits, never ask again."""

    decision: Literal["answer", "nothing"]
    picks: list[_Pick] = Field(description="1 to 3 chapters, each from a different book, best first.")
    heading: str = Field(description="One line for an answer or for nothing.")


def on_ask_model(claude: Claude) -> Claude:
    """The same client, with whatever guards it, on the fast model. The scripted stand-in is kept."""
    if not hasattr(claude, "request"):
        return claude
    moved = copy.copy(claude)
    moved.model = ASK_MODEL
    return moved


def sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+", " ".join(text.split())) if s]


def catalog_text(books: list[dict]) -> str:
    """The shelf, in a fixed order so the same shelf is the same cached prefix. Sentences are numbered, so a
    pick names its sentence and the quote shown is the chapter's own. Authors' names are left out: picking
    doesn't need them, and a line without them can't guess anyone's pronouns."""
    shelf = [
        {
            "book_id": book["_id"],
            "book": book["title"],
            "chapters": [
                {
                    "chapter_id": chapter["id"],
                    "chapter": chapter["title"],
                    "sentences": {
                        n: sentence for n, sentence in enumerate(sentences(chapter_text(chapter)), start=1)
                    },
                }
                for chapter in book.get("chapters", [])
            ],
        }
        for book in sorted(books, key=lambda b: b["_id"])
    ]
    return "<shelf>\n" + json.dumps(shelf, ensure_ascii=False, indent=0) + "\n</shelf>"


def catalog_fingerprint(books: list[dict]) -> str:
    return hashlib.sha256(catalog_text(books).encode()).hexdigest()


def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z]+", text.casefold()))


# "his father" or "her own" is about the author, whatever else the chapter calls he or she. Other nouns
# ("her lab", "his work") are as often about someone in the chapter, so only the pronoun check above applies.
_THEIR_OWN = re.compile(
    r"\b(his|her)\s+(own|father|mother|dad|mom|parents?|family|brother|sister|partner|wife|husband)\b", re.I
)


def _guesses(line: str, text: str = "") -> bool:
    return bool(_FILLER.search(line) or _THEIR_OWN.search(line)) or not (_words(line) & _GENDERED) <= _words(
        text
    )


# Reading a reply as it streams. Structured output arrives as JSON in the schema's field order, so a field
# is ready once its closing quote or bracket has arrived. Only complete values are read; nothing is guessed.


def _string(text: str, name: str) -> str | None:
    found = re.search(rf'"{name}"\s*:\s*"((?:[^"\\]|\\.)*)"', text)
    return json.loads(f'"{found.group(1)}"') if found else None


def _objects(text: str, name: str) -> tuple[list[dict], bool]:
    """The complete objects of the array `name` so far, and whether the array has closed."""
    found = re.search(rf'"{name}"\s*:\s*\[', text)
    if not found:
        return [], False
    objects, depth, start, quoted, escaped = [], 0, 0, False, False
    for i in range(found.end(), len(text)):
        c = text[i]
        if quoted:
            if escaped:
                escaped = False
            elif c == "\\":
                escaped = True
            elif c == '"':
                quoted = False
            continue
        if c == '"':
            quoted = True
        elif c == "{":
            depth += 1
            if depth == 1:
                start = i
        elif c == "}":
            depth -= 1
            if depth == 0:
                objects.append(json.loads(text[start : i + 1]))
        elif c == "]" and depth == 0:
            return objects, True
    return objects, False


class _Shelf:
    """The shelf as the member sees it, for checking picks and choices."""

    def __init__(self, books: list[dict]):
        self.books = {b["_id"]: b for b in books}
        self.chapters = {c["id"]: (b, c) for b in books for c in b.get("chapters", [])}

    def pick(self, raw: dict, taken: set[str]) -> dict | None:
        """The pick as the member sees it, with its fit, or None when it fails a check."""
        try:
            pick = _Pick.model_validate(raw)
        except ValidationError:
            return None
        if pick.fit == "stretch":
            return None
        found = self.chapters.get(pick.chapter_id)
        if found is None or found[0]["_id"] in taken:
            return None
        book, chapter = found
        text = chapter_text(chapter)
        numbered = sentences(text)
        why = " ".join(pick.why.split())
        if not 1 <= pick.sentence <= len(numbered) or not why or len(why) > MAX_WHY or _guesses(why, text):
            return None
        return {
            "fit": pick.fit,
            "book_id": book["_id"],
            "chapter_id": chapter["id"],
            "chapter_title": chapter["title"],
            "sentence": numbered[pick.sentence - 1],
            "why": why,
        }

    def options(self, raw: list[dict]) -> list[dict]:
        """The choices that hold: a label, and at least one book on the shelf no earlier choice brought."""
        kept, seen = [], set()
        for item in raw:
            try:
                option = _Option.model_validate(item)
            except ValidationError:
                continue
            label = " ".join(option.label.split())
            books = [i for i in dict.fromkeys(option.book_ids) if i in self.books and i not in seen][
                :MAX_PICKS
            ]
            if (
                label
                and len(label) <= MAX_LABEL
                and books
                and not _guesses(label)
                and len(kept) < MAX_OPTIONS
            ):
                seen.update(books)
                kept.append({"label": label, "book_ids": books})
        return kept


def _clean_line(line: str | None, limit: int) -> str:
    line = " ".join((line or "").split())
    return "" if len(line) > limit or _guesses(line) else line


async def _text(claude, params: dict) -> AsyncIterator[str]:
    """The reply as it streams, or in one piece from a client that doesn't stream (FakeClaude)."""
    if hasattr(claude, "stream"):
        async for chunk in claude.stream(**params):
            yield chunk
    else:
        yield text_of(await claude.create(**params))


def _request(shelf_text: str, need: str, question: str | None, reply: str | None) -> dict:
    said = f"<need>\n{need[:MAX_NEED]}\n</need>"
    if question is not None:
        said += f"\n<question>\n{question[:MAX_QUESTION]}\n</question>\n<reply>\n{(reply or '')[:MAX_NEED]}\n</reply>"
    schema = _FollowUp if question is not None else _Reply
    return {
        "max_tokens": 1000,
        "system": [
            {"type": "text", "text": load_prompt("discovery/ask"), "cache_control": {"type": "ephemeral"}}
        ],
        "thinking": {"type": "disabled"},
        "output_config": {
            "effort": "low",
            "format": {"type": "json_schema", "schema": transform_schema(schema)},
        },
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": shelf_text, "cache_control": {"type": "ephemeral"}},
                    {"type": "text", "text": said},
                ],
            }
        ],
    }


_indexes: dict[str, instant.Index] = {}


def word_match(books: list[dict], need: str, limit: int = INSTANT_BOOKS) -> list[str]:
    """The books a word match finds, best first: what the shelf shows while the Librarian reads."""
    key = catalog_fingerprint(books)
    if key not in _indexes:
        _indexes.clear()
        _indexes[key] = instant.Index(books)
    return [r["book"]["_id"] for r in _indexes[key].search(need, limit)]


async def librarian(
    claude,
    books: list[dict],
    need: str,
    *,
    asker_id: str | None = None,
    question: str | None = None,
    reply: str | None = None,
) -> AsyncIterator[dict]:
    """The events of one search, in order:

    - `{"type": "words", "book_ids": [...]}`: the word match, at once, before any call.
    - `{"type": "decision", "decision": "answer" | "ask" | "nothing"}`, as soon as the model has decided
    - for "ask": `{"type": "question", "question": "...", "options": [{"label", "book_ids"}]}`
    - for "answer": `{"type": "pick", "book_id", "chapter_id", "chapter_title", "sentence", "why"}`, each as
      soon as it's checked
    - for "answer" or "nothing": `{"type": "heading", "heading": "..."}`, one line, when it's clean
    - `{"type": "done", "decision": ..., "rejected": n, "failed": bool}`: the decision as it turned out. An
      answer whose picks all failed is "nothing", and so is a question with fewer than 2 choices left.

    A failed call ends with a "nothing" done and `failed` true, never an error. `question` and `reply` are
    the member's answer to the one question; the reply then never asks again.
    """
    shown = [book for book in books if book["author_id"] != asker_id]
    yield {"type": "words", "book_ids": word_match(shown, " ".join(filter(None, [need, reply])))}
    if not shown or not need.strip():
        yield {"type": "done", "decision": "nothing", "rejected": 0, "failed": False}
        return
    shelf = _Shelf(shown)
    text, decision, decided, closed, failed = "", None, False, False, False
    picks: list[dict] = []
    held: dict | None = None
    finished = False
    taken: set[str] = set()
    seen = rejected = 0
    try:
        async for chunk in _text(claude, _request(catalog_text(shown), need, question, reply)):
            text += chunk
            if not decided:
                decision = _string(text, "decision")
                if decision is None:
                    continue
                decided = True
                yield {"type": "decision", "decision": decision}
            if decision == "ask" and not closed:
                raw, closed = _objects(text, "options")
                if closed:
                    asked = _clean_line(_string(text, "question"), MAX_QUESTION)
                    options = shelf.options(raw)
                    rejected += len(raw) - len(options)
                    if asked and len(options) >= MIN_OPTIONS:
                        yield {"type": "question", "question": asked, "options": options}
                    else:
                        decision = "nothing"
            if decision == "answer" and not finished:
                raw, finished = _objects(text, "picks")
                for item in raw[seen:]:
                    pick = shelf.pick(item, taken) if len(picks) < MAX_PICKS else None
                    # A leaning book that doesn't fit breaks the shelf's promise. An exact fit leans out at
                    # once. A close one is held, and leans out at the end only if nothing exact came.
                    if pick is not None and pick.pop("fit") != "exact":
                        if held is None:
                            held = pick
                        else:
                            rejected += 1
                        continue
                    if pick is None:
                        rejected += 1
                        continue
                    taken.add(pick["book_id"])
                    picks.append(pick)
                    yield {"type": "pick", **pick}
                seen = len(raw)
                # Once the list has closed, nothing exact is coming: the held pick leans out now, before
                # the heading is written.
                if finished and held is not None:
                    if picks:
                        rejected += 1
                    else:
                        picks.append(held)
                        yield {"type": "pick", **held}
                    held = None
        if not decided:
            raise ValueError("The reply ended before its decision.")
        heading = _clean_line(_string(text, "heading"), MAX_HEADING)
        if heading and decision in ("answer", "nothing"):
            yield {"type": "heading", "heading": heading}
    except (APIError, ClaudeRefused, BudgetExceeded, ValueError) as error:
        logger.warning("Ask the Librarian failed: %s", type(error).__name__)
        failed = True
    if failed or (decision == "answer" and not picks) or (decision == "ask" and not closed):
        decision = "nothing"
    yield {"type": "done", "decision": decision or "nothing", "rejected": rejected, "failed": failed}


def _key(need: str, question: str | None, reply: str | None, shown: list[dict]) -> str:
    asked = f"{_normalize(question or '')}\n{_normalize(reply or '')}"
    return hashlib.sha256(f"{_normalize(need)}\n{asked}\n{catalog_fingerprint(shown)}".encode()).hexdigest()


async def cached_librarian(
    database: AsyncDatabase,
    claude,
    books: list[dict],
    need: str,
    *,
    asker_id: str | None = None,
    question: str | None = None,
    reply: str | None = None,
) -> AsyncIterator[dict]:
    """`librarian`, replayed from the cache when the same need (and reply) was asked of the same shelf in
    the last week. A changed book changes the shelf, so its answers are asked again. A failed call isn't
    kept."""
    # Keyed on the shelf as this member sees it (never with their own book), so members without a book
    # share answers.
    key = _key(need, question, reply, [book for book in books if book["author_id"] != asker_id])
    now = datetime.now(UTC)
    hit = await database.librarian_answers.find_one({"_id": key, "expires_at": {"$gt": now}})
    events = librarian(claude, books, need, asker_id=asker_id, question=question, reply=reply)
    if hit is not None:
        # The word match is free and always fresh; the rest is the stored answer.
        yield await anext(events)
        await events.aclose()
        for event in hit["events"]:
            yield event
        return
    kept = []
    async for event in events:
        if event["type"] != "words":
            kept.append(event)
        yield event
    if not kept[-1]["failed"]:
        await database.librarian_answers.replace_one(
            {"_id": key},
            {"_id": key, "events": kept, "created_at": now, "expires_at": now + timedelta(days=ANSWER_DAYS)},
            upsert=True,
        )
