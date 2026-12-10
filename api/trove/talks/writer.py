"""Write a book from a person's own words in a public source, or refuse with a reason.

    words -> thin? refuse, no call
          -> Sonnet writes (talks/write) -> not enough? refuse
          -> code checks + Haiku audit (talks/audit) -> problems? a rewrite with them, checked again (twice at most)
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
from trove.books.lines import fit
from trove.books.models import MAX_TOPIC as BOOK_TOPIC
from trove.books.models import MAX_TOPICS as BOOK_TOPICS
from trove.books.service import EditRefused, check_text
from trove.discovery.facts import Facts
from trove.interview.engine import MAX_BLURB, MAX_BOOK_TITLE, MAX_CHAPTERS, MIN_CHAPTERS
from trove.interview.engine import MAX_CHAPTER_TITLE as BOOK_CHAPTER_TITLE
from trove.interview.facts import read_facts
from trove.talks.sources import Material, Spend, ask

WRITE_MODEL = "claude-sonnet-5-5"
WRITE_EFFORT = "medium"
AUDIT_MODEL = "claude-haiku-5-5"
AUDIT_EFFORT = "medium"
# A slip the audit names (a dropped hedge, "I" for "we") usually takes one rewrite, sometimes two.
MAX_REWRITES = 2
# Below this there can't be three chapters standing on words of their own, so nothing is spent finding out.
MIN_PASSAGES, MIN_OWN_WORDS = 4, 150
MAX_TITLE, MAX_CHAPTER_TITLE, MAX_CHAPTER_TEXT = MAX_BOOK_TITLE, BOOK_CHAPTER_TITLE, 1200
MAX_ABOUT_LINE, MAX_TOPIC = 140, BOOK_TOPIC
# A cut keeps at least this much: a back cover is 2 to 4 sentences and a chapter 3 or 4 (interview/_blurb.md, _chapter.md).
MIN_BLURB_SENTENCES, MIN_CHAPTER_SENTENCES = 2, 3
_SENTENCE = re.compile(r"(?<=[.!?])\s+")
# The book writer's own limits (interview/_chapter.md, talks/write.md), checked so the rewrite gets them as facts.
MAX_TITLE_WORDS, MAX_CHAPTER_TITLE_WORDS = 7, 8
MIN_TOPICS, MAX_TOPICS = 2, BOOK_TOPICS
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


class Problem(BaseModel):
    # "title", "blurb", "about_line", "ask_me_about" or "chapter N" (from 1)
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
    about_line: str | None
    ask_me_about: list[str] | None
    # Hidden search facts (discovery/facts.py), CWRU degrees included: found by search, never shown.
    facts: Facts = field(default_factory=Facts)
    # Each chapter's line on the contents page, in chapter order (books/lines.py); None where none passed.
    contents_lines: list[str | None] = field(default_factory=list)


@dataclass
class Written:
    book: TalkBook | None = None
    refused: str | None = None
    spend: Spend = field(default_factory=Spend)
    # Every round's problems, for evals and a human reviewing a batch: (round, problems).
    rounds: list[tuple[int, list[Problem]]] = field(default_factory=list)
    dropped: list[str] = field(default_factory=list)
    # Page fields that still failed, so they were left off the book.
    left_off: list[str] = field(default_factory=list)
    # Sentences cut because they still failed: "where: sentence".
    cut: list[str] = field(default_factory=list)


async def write_book(claude: Claude, material: Material) -> Written:
    written = Written()
    if len(material.passages) < MIN_PASSAGES or material.own_words() < MIN_OWN_WORDS:
        written.refused = (
            f"Too thin: {len(material.passages)} passages and {material.own_words()} words of their own "
            f"(a book needs at least {MIN_PASSAGES} and {MIN_OWN_WORDS})."
        )
        return written
    draft = await _write(claude, material, written.spend)
    for round_number in range(1, MAX_REWRITES + 2):
        if not draft.enough:
            written.refused = (
                f"Not enough for a book: {draft.not_enough_because.strip() or 'no reason given'}"
            )
            return written
        problems = await _problems(claude, material, draft, written.spend)
        written.rounds.append((round_number, problems))
        if not problems or round_number > MAX_REWRITES:
            break
        draft = await _write(claude, material, written.spend, draft, problems)
    _settle(material, draft, problems, written)
    if written.book is not None:
        facts, cost = await read_facts(claude, facts_text(material), kind="notes on a public interview")
        written.spend.dollars += cost
        written.spend.calls += 1
        written.book.facts = stated_schools(material, facts)
        await _contents_lines(claude, written)
    return written


async def _contents_lines(claude: Claude, written: Written) -> None:
    """The contents lines, by the same step every book's lines come from, written from the finished chapters."""
    book = written.book
    chapters = [{"id": str(n), "title": c.title, "text": c.text} for n, c in enumerate(book.chapters)]
    found = await fit(
        claude,
        {"title": book.title, "blurb": book.blurb, "chapters": chapters},
        lines=[c["id"] for c in chapters],
    )
    written.spend.dollars += found.cost
    written.spend.calls += 1
    book.contents_lines = [found.lines.get(c["id"]) for c in chapters]


def facts_text(material: Material) -> str:
    """What the facts are read from: the source's own lines about them (CWRU tie, what they do) and their words.
    Search facts may come from the source as a whole, narration included, since they're never shown; the book may
    not."""
    lines = [f"Name: {material.full_name}"]
    lines += [f"CWRU tie: {material.cwru_stated}"] if material.cwru_stated else []
    lines += [f"What they do: {material.what_they_do}"] if material.what_they_do else []
    lines += [f"The source says: {line}" for line in material.facts_stated]
    words = "\n".join(f"- {passage.words}" for passage in material.passages)
    return "\n".join(lines) + f"\n\nTheir words:\n{words}"


def _settle(material: Material, draft: TalkDraft, problems: list[Problem], written: Written) -> Written:
    """What still fails after the rewrites: a flagged sentence is cut where enough is left without it, since a
    cut can only take words away; otherwise the chapter is dropped, or the book refused."""
    blurb, problems = _cut(draft.blurb, "blurb", problems, MIN_BLURB_SENTENCES, written)
    chapters = []
    for number, chapter in enumerate(draft.chapters, start=1):
        text, problems = _cut(chapter.text, f"chapter {number}", problems, MIN_CHAPTER_SENTENCES, written)
        if any(p.where == f"chapter {number}" for p in problems):
            written.dropped.append(chapter.title)
        else:
            chapters.append(
                TalkChapter(title=chapter.title, text=text, quotes=_grounded(material, chapter.quotes))
            )
    failing = {problem.where for problem in problems}
    # The book can't go without its title or blurb. Its page can go without a line: what still fails is left
    # off, for the person to fill in when they claim it, rather than costing them the book.
    whole = sorted(failing & {"title", "blurb"})
    if whole:
        reasons = "; ".join(f"{p.where}: {p.why}" for p in problems if p.where in whole)
        written.refused = (
            f"Couldn't ground the {' and '.join(whole)} after {MAX_REWRITES} rewrites ({reasons})."
        )
    elif len(chapters) < MIN_CHAPTERS:
        written.refused = (
            f"Only {len(chapters)} chapters held up against their words (a book needs {MIN_CHAPTERS})."
        )
    else:
        written.book = TalkBook(
            title=draft.title.strip(),
            blurb=blurb,
            chapters=chapters,
            about_line=None if "about_line" in failing else draft.about_line.strip() or None,
            ask_me_about=_topics_left(draft.ask_me_about, [p for p in problems if p.where == "ask_me_about"]),
        )
        written.left_off = sorted(failing & {"about_line", "ask_me_about"})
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
    content = f"{_words(material)}{_about_them(material)}\n\n<draft>\n{json.dumps(shown, indent=1, ensure_ascii=False)}\n</draft>"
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
        if len(chapter.title.split()) > MAX_CHAPTER_TITLE_WORDS:
            problems.append(Problem(where=where, words=chapter.title, why="Its title is over 8 words."))
        if len(chapter.title) > MAX_CHAPTER_TITLE or len(chapter.text) > MAX_CHAPTER_TEXT:
            problems.append(Problem(where=where, why="Its title or text is too long."))
    if len(draft.title.split()) > MAX_TITLE_WORDS:
        problems.append(Problem(where="title", words=draft.title, why="Over 7 words."))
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
        problems.append(
            Problem(
                where="ask_me_about",
                why=f"It needs {MIN_TOPICS} to {MAX_TOPICS} topics of at most {MAX_TOPIC} characters.",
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


def _cut(
    text: str, where: str, problems: list[Problem], keep: int, written: Written
) -> tuple[str, list[Problem]]:
    """The text without the sentences its problems quote, if every problem quotes one and `keep` sentences are
    left. Returns the text and the problems still standing."""
    mine = [p.words.strip() for p in problems if p.where == where]
    sentences = _SENTENCE.split(text.strip())
    homes = [{n for n, sentence in enumerate(sentences) if words and words in sentence} for words in mine]
    flagged = set().union(*homes) if homes else set()
    # Nothing to cut, or a problem that names no sentence of this text (its title, a missing quote).
    if not mine or not all(homes) or len(sentences) - len(flagged) < keep:
        return text.strip(), problems
    written.cut += [f"{where}: {sentences[n]}" for n in sorted(flagged)]
    left = " ".join(sentence for n, sentence in enumerate(sentences) if n not in flagged)
    return left, [p for p in problems if p.where != where]


def _topics_left(topics: list[str], problems: list[Problem]) -> list[str] | None:
    """The topics no problem names; none at all if a problem names no topic in particular or too few are left."""
    named = [p.words.strip().casefold() for p in problems]
    if any(
        not words or not any(words in t.casefold() or t.casefold() in words for t in topics)
        for words in named
    ):
        return None
    left = [t.strip() for t in topics if not any(w in t.casefold() or t.casefold() in w for w in named)]
    return left if MIN_TOPICS <= len(left) <= MAX_TOPICS else None


def stated_schools(material: Material, facts: Facts) -> Facts:
    """The facts with only the CWRU degrees whose class year the source states: a year in a degree is a claim
    about them, and the tie line is the one place the source makes it."""
    stated = set(_DIGITS.findall(material.cwru_stated or ""))
    kept = [
        school
        for school in facts.schools
        if school.year is None or {str(school.year), str(school.year)[-2:]} & stated
    ]
    return facts.model_copy(update={"schools": kept})


def _grounded(material: Material, quotes: list[str]) -> list[str]:
    kept = []
    for quote in quotes:
        if material.find(quote) is not None and quote.strip() not in kept:
            kept.append(quote.strip())
    return kept


def _person(material: Material) -> str:
    return f"<person>\nName: {material.full_name}\n</person>{_about_them(material)}"


def _about_them(material: Material) -> str:
    """What the source says about them, for the about line alone (Josef, 2026-12-09: it may name their company)."""
    said = ([material.what_they_do] if material.what_they_do else []) + material.facts_stated
    if not said:
        return ""
    listed = "\n".join(f"- {line}" for line in said)
    return f"\n\n<what_the_source_says>\n{listed}\n</what_the_source_says>"


def _words(material: Material) -> str:
    listed = "\n\n".join(
        f"{n}. [{passage.context}] {passage.words}" for n, passage in enumerate(material.passages, start=1)
    )
    return f"<their_words>\n{listed}\n</their_words>"
