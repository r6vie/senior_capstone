"""Write a book from a person's own words in a public source, or refuse with a reason.

    words -> thin? refuse, no call
          -> Sonnet writes (talks/write) -> not enough? refuse
          -> code checks + Haiku audit (talks/audit) -> problems? one rewrite with them, checked again
          -> chapters still failing are dropped; a book-level field still failing, or under 3 chapters, refuses

The code checks are the absolute part of the grounding rule: every quote is found word for word in their words,
each chapter stands on a passage of its own, and nothing holds contact details. The audit catches what code
can't: a sentence that says more than any passage does.
"""

import json
import re
from dataclasses import dataclass, field

from pydantic import BaseModel

from trove.ai.client import Claude
from trove.books.service import EditRefused, check_text
from trove.interview.engine import MAX_BLURB, MAX_CHAPTERS, MIN_CHAPTERS
from trove.talks.sources import Material, Spend, ask

WRITE_MODEL = "claude-sonnet-5-5"
WRITE_EFFORT = "medium"
AUDIT_MODEL = "claude-haiku-5-5"
AUDIT_EFFORT = "medium"
# Below this there can't be three chapters standing on words of their own, so nothing is spent finding out.
MIN_PASSAGES, MIN_OWN_WORDS = 4, 150
MAX_TITLE, MAX_CHAPTER_TITLE, MAX_CHAPTER_TEXT = 80, 100, 1200
MAX_ABOUT_LINE, MAX_TOPIC = 140, 60
MIN_TOPICS, MAX_TOPICS = 3, 5
_DIGITS = re.compile(r"\d+")


class Conversation(BaseModel):
    name: str
    passage: str


class TalkChapter(BaseModel):
    title: str
    text: str
    quotes: list[str]


class TalkDraft(BaseModel):
    material: list[Conversation]
    enough: bool
    not_enough_because: str
    title: str
    blurb: str
    chapters: list[TalkChapter]
    about_line: str
    about_quote: str
    ask_me_about: list[str]
    cwru: str | None


class Problem(BaseModel):
    # "title", "blurb", "about_line", "ask_me_about", "cwru" or "chapter N" (from 1)
    where: str
    words: str = ""
    why: str


class Audit(BaseModel):
    problems: list[Problem]


@dataclass
class TalkBook:
    title: str
    blurb: str
    chapters: list[TalkChapter]
    about_line: str
    ask_me_about: list[str]
    cwru: str | None


@dataclass
class Written:
    book: TalkBook | None = None
    refused: str | None = None
    spend: Spend = field(default_factory=Spend)
    # Every round's problems, for evals and a human reviewing a batch: (round, problems).
    rounds: list[tuple[int, list[Problem]]] = field(default_factory=list)
    dropped: list[str] = field(default_factory=list)


async def write_book(claude: Claude, material: Material) -> Written:
    written = Written()
    if len(material.passages) < MIN_PASSAGES or material.own_words() < MIN_OWN_WORDS:
        written.refused = (
            f"Too thin: {len(material.passages)} passages and {material.own_words()} words of their own "
            f"(a book needs at least {MIN_PASSAGES} and {MIN_OWN_WORDS})."
        )
        return written
    draft = await _write(claude, material, written.spend)
    if not draft.enough:
        written.refused = f"Not enough for a book: {draft.not_enough_because.strip() or 'no reason given'}"
        return written
    problems = await _problems(claude, material, draft, written.spend)
    written.rounds.append((1, problems))
    if problems:
        draft = await _write(claude, material, written.spend, draft, problems)
        if not draft.enough:
            written.refused = (
                f"Not enough for a book: {draft.not_enough_because.strip() or 'no reason given'}"
            )
            return written
        problems = await _problems(claude, material, draft, written.spend)
        written.rounds.append((2, problems))
    return _settle(material, draft, problems, written)


def _settle(material: Material, draft: TalkDraft, problems: list[Problem], written: Written) -> Written:
    """Drop the chapters still failing; refuse if anything the whole book needs is still failing."""
    failing = {problem.where for problem in problems}
    chapters = []
    for number, chapter in enumerate(draft.chapters, start=1):
        if f"chapter {number}" in failing:
            written.dropped.append(chapter.title)
        else:
            chapters.append(chapter.model_copy(update={"quotes": _grounded(material, chapter.quotes)}))
    # A CWRU line the source doesn't state is left off; the rest of the page can't be.
    whole = sorted(failing & {"title", "blurb", "about_line", "ask_me_about"})
    if whole:
        reasons = "; ".join(f"{p.where}: {p.why}" for p in problems if p.where in whole)
        written.refused = f"Couldn't ground the {', '.join(whole)} after a rewrite ({reasons})."
    elif len(chapters) < MIN_CHAPTERS:
        written.refused = (
            f"Only {len(chapters)} chapters held up against their words (a book needs {MIN_CHAPTERS})."
        )
    else:
        written.book = TalkBook(
            title=draft.title.strip(),
            blurb=draft.blurb.strip(),
            chapters=chapters,
            about_line=draft.about_line.strip(),
            ask_me_about=[topic.strip() for topic in draft.ask_me_about],
            cwru=None if "cwru" in failing else (draft.cwru or "").strip() or None,
        )
    return written


async def _write(
    claude: Claude,
    material: Material,
    spend: Spend,
    earlier: TalkDraft | None = None,
    problems: list[Problem] | None = None,
) -> TalkDraft:
    content = f"{_person(material)}\n\n{_words(material)}"
    if earlier is not None:
        listed = "\n".join(f"- {p.where}: {p.words!r}: {p.why}" for p in problems or [])
        content += f"\n\n<your_draft>\n{earlier.model_dump_json(indent=1)}\n</your_draft>\n\n<problems>\n{listed}\n</problems>"
    return await ask(
        claude, "talks/write", content, TalkDraft, model=WRITE_MODEL, effort=WRITE_EFFORT, spend=spend
    )


async def _problems(claude: Claude, material: Material, draft: TalkDraft, spend: Spend) -> list[Problem]:
    """What code finds, then what the audit finds in a draft code didn't already fail outright."""
    found = check(material, draft)
    shown = {
        "title": draft.title,
        "blurb": draft.blurb,
        "about_line": draft.about_line,
        "ask_me_about": draft.ask_me_about,
        "chapters": [
            {"chapter": n, "title": c.title, "text": c.text} for n, c in enumerate(draft.chapters, 1)
        ],
    }
    content = f"{_words(material)}\n\n<draft>\n{json.dumps(shown, indent=1, ensure_ascii=False)}\n</draft>"
    audit = await ask(
        claude, "talks/audit", content, Audit, model=AUDIT_MODEL, effort=AUDIT_EFFORT, spend=spend
    )
    known = {"title", "blurb", "about_line", "ask_me_about"} | {f"chapter {n}" for n in range(1, 9)}
    return found + [problem for problem in audit.problems if problem.where.strip() in known]


def check(material: Material, draft: TalkDraft) -> list[Problem]:
    """The checks code can make for certain. Plain facts, phrased for the writer's rewrite."""
    problems = []
    count = len(draft.chapters)
    if not MIN_CHAPTERS <= count <= MAX_CHAPTERS:
        problems.append(Problem(where="title", why=f"The book has {count} chapters; it needs 3 to 5."))
    # Which chapter first stood on each passage: a chapter with no passage of its own repeats another.
    homes: dict[int, int] = {}
    for number, chapter in enumerate(draft.chapters, start=1):
        where = f"chapter {number}"
        found = {home for quote in chapter.quotes if (home := material.find(quote)) is not None}
        if not found:
            problems.append(
                Problem(
                    where=where,
                    why="None of its quotes is copied word for word from one passage of their words, "
                    "at least 5 words long.",
                )
            )
        elif all(home in homes for home in found):
            problems.append(
                Problem(where=where, why=f"It stands only on passages chapter {homes[min(found)]} uses.")
            )
        for home in found:
            homes.setdefault(home, number)
        if len(chapter.title) > MAX_CHAPTER_TITLE or len(chapter.text) > MAX_CHAPTER_TEXT:
            problems.append(Problem(where=where, why="Its title or text is too long."))
    if len(draft.title) > MAX_TITLE:
        problems.append(Problem(where="title", why=f"Longer than {MAX_TITLE} characters."))
    if len(draft.blurb) > MAX_BLURB:
        problems.append(Problem(where="blurb", why=f"Longer than {MAX_BLURB} characters."))
    if len(draft.about_line) > MAX_ABOUT_LINE:
        problems.append(Problem(where="about_line", why=f"Longer than {MAX_ABOUT_LINE} characters."))
    if material.find(draft.about_quote) is None:
        problems.append(
            Problem(where="about_line", why="Its quote isn't copied word for word from their words.")
        )
    topics = draft.ask_me_about
    if not MIN_TOPICS <= len(topics) <= MAX_TOPICS or any(
        len(t) > MAX_TOPIC or not t.strip() for t in topics
    ):
        problems.append(Problem(where="ask_me_about", why="It needs 3 to 5 topics of at most 60 characters."))
    if draft.cwru and not _states(material.cwru_stated, draft.cwru):
        problems.append(
            Problem(
                where="cwru",
                words=draft.cwru,
                why=f"The source ties them to CWRU only as: {material.cwru_stated or 'nothing'}.",
            )
        )
    for where, texts in [
        ("title", [draft.title]),
        ("blurb", [draft.blurb]),
        ("about_line", [draft.about_line]),
        ("ask_me_about", topics),
        *((f"chapter {n}", [c.title, c.text]) for n, c in enumerate(draft.chapters, 1)),
    ]:
        try:
            check_text(*texts)
        except EditRefused:
            problems.append(Problem(where=where, why="It holds contact details."))
    return problems


def _states(stated: str | None, cwru: str) -> bool:
    """Every number in the CWRU line (a class year) is one the source gives."""
    return bool(stated) and set(_DIGITS.findall(cwru)) <= set(_DIGITS.findall(stated or ""))


def _grounded(material: Material, quotes: list[str]) -> list[str]:
    kept = []
    for quote in quotes:
        if material.find(quote) is not None and quote.strip() not in kept:
            kept.append(quote.strip())
    return kept


def _person(material: Material) -> str:
    tie = material.cwru_stated or "not stated"
    return f"<person>\nName: {material.full_name}\nCWRU: {tie}\n</person>"


def _words(material: Material) -> str:
    listed = "\n\n".join(
        f"{n}. [{passage.context}] {passage.words}" for n, passage in enumerate(material.passages, start=1)
    )
    return f"<their_words>\n{listed}\n</their_words>"
