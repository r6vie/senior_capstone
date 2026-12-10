"""The interview engine: the AI half of the interview (docs/trove.md §4, §9.3, §9.4).

Stateless functions over the transcript. The interview service stores turns and calls these;
nothing here touches the database. Prompts live in trove/ai/prompts/interview/.

Errors: ClaudeRefused when Claude declines, Anthropic SDK errors as they come, and ValueError
(pydantic's ValidationError is one) when a reply is unusable even after a retry.
"""

import json
import re
from collections.abc import Callable
from difflib import SequenceMatcher
from typing import Annotated, Any, Literal
from uuid import uuid4

from anthropic import transform_schema
from pydantic import AfterValidator, BaseModel, Field, model_validator

from trove.ai.client import Claude, text_of
from trove.ai.prompts import load_prompt

Phase = Literal["sweep", "dig", "shape"]
# Turns after the first interview: a question of an adding round (I3), or the question after a reading (I6).
TurnPhase = Literal["sweep", "dig", "shape", "adding", "reading"]

# The Librarian calls the book as soon as it holds one (Josef, 2026-12-09): the member can add more in later rounds,
# so there's no reason to run long, and no target either way. This supersedes his 2026-12-08 ruling that it
# closes only when no big thread is left. Neither number is ever told to the interviewer, since a number anchors:
# before MIN_ANSWERS a close is refused in code (Josef, 2026-12-09: 4, it was 6), and of the ceiling it hears only
# that a question is the last it can ask. There is no finishing early for the member (Josef, 2026-12-07): the
# engine alone ends the interview. Before the stop it ends only once its threads hold a book (material_holds).
# At the stop, MAX_QUESTIONS answered or MAX_TURNS in all, it always ends (Josef, 2026-12-07, a hard stop):
# the book is written from what's there, a shorter book of 1 or 2 grounded chapters if that's all it holds
# (MIN_SHORT_CHAPTERS), which rounds of adding grow later.
MIN_ANSWERS = 4
MAX_QUESTIONS = 12
# Skipped questions don't count toward MAX_QUESTIONS (skips are never counted, §4), so a limit on all
# questions keeps an interview from running forever. Reached with fewer than MIN_ANSWERS, the interview
# pauses once (`at_limit`, everything saved); after that the member answers on until MIN_ANSWERS.
MAX_TURNS = 16
# Past the pause a skip still costs a question, so past this many turns a question can only be answered.
MAX_TURNS_EVER = 30
# The interviewer hears which area the fixed first question opened while it writes this many more.
MIN_SWEEP = 2
# Answers run thin (docs/trove.md §4, §9.9) when this many of the last few are short or unsure.
# The signal is internal: it changes the angle of the next question and is never shown.
THIN_WINDOW, THIN_SWITCH = 3, 2
SHORT_ANSWER_WORDS, UNSURE_ANSWER_WORDS = 10, 15
MIN_CHAPTERS, MAX_CHAPTERS = 3, 5
# Enough for a book is three solid chapters and one more candidate, so the writer can choose and drop the
# weakest (Josef, 2026-12-09). The candidate needs a quote of its own, not yet a moment.
SPARE_CANDIDATES = 1
# A first book is never refused for being thin (Josef, 2026-12-07): with fewer than MIN_CHAPTERS grounded
# chapters it has as many as there are, down to this. Every one still stands on a real quote; with none to
# stand on, there's no book yet and the member comes back to add (service.needs_words).
MIN_SHORT_CHAPTERS = 1
# A quote shorter than this can't show a chapter is theirs ("I made it.").
MIN_QUOTE_WORDS = 5
# A book may grow past its first version, to this many chapters (docs/review/decisions.md, row 1).
MAX_BOOK_CHAPTERS = 8
# A round of adding is short. Skips count only toward the second limit, so skipping can't run forever.
MAX_ADDING_ANSWERS, MAX_ADDING_TURNS = 5, 9
# A proposed chapter title this close to a spark's title is someone else's title, so it's rejected.
SPARK_TITLE_TOO_CLOSE = 0.8
# Capitalized words that aren't names, for checking reading answers. Anything else capitalized is
# treated as a name: at worst a quote is dropped, which the member never sees as a loss of their words.
NOT_NAMES = frozenset(
    [
        "a",
        "about",
        "after",
        "again",
        "all",
        "also",
        "although",
        "an",
        "and",
        "another",
        "any",
        "are",
        "as",
        "at",
        "because",
        "been",
        "before",
        "being",
        "both",
        "but",
        "by",
        "can",
        "could",
        "did",
        "do",
        "does",
        "during",
        "each",
        "even",
        "every",
        "few",
        "first",
        "for",
        "from",
        "had",
        "has",
        "have",
        "he",
        "her",
        "here",
        "his",
        "how",
        "i",
        "i'd",
        "i'll",
        "i'm",
        "i've",
        "if",
        "in",
        "into",
        "is",
        "it",
        "it's",
        "its",
        "just",
        "last",
        "later",
        "like",
        "maybe",
        "more",
        "most",
        "much",
        "my",
        "next",
        "no",
        "not",
        "now",
        "of",
        "on",
        "once",
        "one",
        "only",
        "or",
        "other",
        "our",
        "out",
        "over",
        "really",
        "she",
        "since",
        "so",
        "some",
        "someone",
        "still",
        "such",
        "than",
        "that",
        "that's",
        "the",
        "their",
        "them",
        "then",
        "there",
        "these",
        "they",
        "they'd",
        "this",
        "those",
        "though",
        "to",
        "two",
        "until",
        "usually",
        "very",
        "was",
        "we",
        "we'd",
        "were",
        "what",
        "when",
        "where",
        "which",
        "while",
        "who",
        "why",
        "will",
        "with",
        "would",
        "yes",
        "you",
        "your",
        "honestly",
    ]
)
# The author's summary on the book's plate (the `blurb` field), and the titles, fit the page as it's set: text never
# shrinks to fit, so the caps came down instead (docs/design/system.md, "Build handoff: the book", Josef 2026-12-09).
MAX_BLURB = 300
MAX_BOOK_TITLE = 60
MAX_CHAPTER_TITLE = 60
# A chapter's text: the prompts ask for 3 to 5 sentences, about 60-110 words. Longer text is cut back to
# its last whole sentence that fits.
MAX_TEXT = 900
_FRAMING = re.compile(
    r"\b(this chapter|the chapter|the reader|readers|this book|my book|the call|a call)\b", re.I
)

# Questions are on the member's critical path, so they think less than the one-off book steps. Low
# answers in about 3 s against medium's 5-6 s, and the 8-question evals found the questions as good
# (2026-11-23).
QUESTION_EFFORT = "low"
BOOK_EFFORT = "high"
# The titles are the only thing the member waits on when the interview ends, so they come from their own call,
# beside the pool. Medium answers in 7-11 s against the 25-50 s of the pool; a blind judge ranked its titles
# above the pool call's on 3 of 4 interviews, and Sonnet's last on all 4 (2026-12-07).
TITLE_EFFORT = "medium"
MAX_TOKENS = 16000


class NotEnoughMaterial(ValueError):
    """The answers can't yet make enough grounded chapters. Trying again can't help: only more answers can."""


class Turn(BaseModel):
    question: str
    # Empty when the member skipped the question.
    answer: str
    phase: TurnPhase
    # The entry of the interviewer's map the question was on, for counting questions per entry. None on turns
    # saved before the map, on fixed questions and in rounds of adding.
    area: str | None = None


class Thread(BaseModel):
    thread: str = Field(description="A few words naming the thread.")
    has_moment: bool = Field(description="Whether the member gave a specific moment or method for it.")
    missing: str = Field(description="One line on what this thread still needs.")
    quote: str = Field(
        "",
        description="The member's own words that best ground this thread, copied exactly from one answer "
        "(a sentence or a phrase of at least five words). Empty if they haven't said one yet.",
    )


class MapEntry(BaseModel):
    name: str = Field(description="A few words naming a part of their life or a quality; reused exactly.")
    kind: Literal["area", "quality"]
    note: str = Field(
        description="One line: what you know of it, and what a chapter from it would still need."
    )
    # An open door left for the member's next round, so calling the book loses nothing. Kept with the interview,
    # and handed to each round of adding (`left_open`).
    next_time: bool = Field(False, description="An open door you're leaving for the member's next round.")


class NextTurn(BaseModel):
    question: str
    phase: Phase
    ready_for_reveal: bool
    # A few words for "Last time you were telling me about {topic}." Display only, never the book.
    topic: str
    # The spark this question works from, if any.
    spark_id: str | None = None
    # The private thread ranking behind this question, handed to the next one so it builds on it.
    threads: list[Thread] = []
    # The private map of the member (their areas and qualities), handed on the same way, and the entry this
    # question is on.
    breadth: list[MapEntry] = []
    area: str | None = None


class AddingTurn(BaseModel):
    """The next step of an adding round. `done` means no more questions: `question` is empty."""

    question: str
    topic: str
    done: bool
    spark_id: str | None = Field(None, description="The id of the spark this question works from, if any.")


def old_chapter_shape(data: Any) -> Any:
    """Chapters saved before 2026-12-05 had a short `summary` and sometimes a longer `body` instead of one
    `text`. The body, where there is one, is the closer of the two to a chapter's text now. Read here until
    scripts/migrate_chapter_text.py has run on every database."""
    if isinstance(data, dict) and "text" not in data and ("summary" in data or "body" in data):
        text = data.get("body") or data.get("summary") or ""
        data = {k: v for k, v in data.items() if k not in ("summary", "body", "body_edited")}
        data["text"] = text
    return data


class DraftChapter(BaseModel):
    id: str
    title: str
    # 3 to 5 sentences in the member's voice: what readers and the author both see.
    text: str
    quotes: list[str]

    @model_validator(mode="before")
    @classmethod
    def _old_shape(cls, data: Any) -> Any:
        return old_chapter_shape(data)


class TitleOption(BaseModel):
    title: str
    why: str


class Draft(BaseModel):
    pool: list[DraftChapter]
    titles: list[TitleOption]
    # The back cover for the pool as a whole. None only on drafts saved before blurbs existed.
    blurb: str | None = None


class FinishedBook(BaseModel):
    chapters: list[DraftChapter]
    blurb: str | None


class CurrentChapter(BaseModel):
    title: str
    text: str

    @model_validator(mode="before")
    @classmethod
    def _old_shape(cls, data: Any) -> Any:
        return old_chapter_shape(data)


class Change(BaseModel):
    """One proposed change to a book on the shelf, which the member approves or declines."""

    id: str
    kind: Literal["new", "improve", "remove"]
    # The chapter an `improve` replaces or a `remove` takes out. Null for a new chapter.
    chapter_id: str | None
    title: str
    text: str
    quotes: list[str]
    # One line to the member on what changed.
    note: str
    # What's there now, so the member can compare. Null for a new chapter.
    current: CurrentChapter | None
    # Where a new chapter goes, 1 being first. Null means last.
    position: int | None = None

    @model_validator(mode="before")
    @classmethod
    def _old_shape(cls, data: Any) -> Any:
        return old_chapter_shape(data)


class Revision(BaseModel):
    changes: list[Change]
    # The back cover if every change is approved. Null means it has to be written first.
    blurb: str | None
    # No changes survive, and at least one was dropped only for naming someone or somewhere.
    dropped_for_names: bool = False
    # Then, the words in the reading answers that count as names, in the order they were said.
    dropped_words: list[str] = []


# What Claude returns. Ids and quote checks are added in code, never trusted to the model.


class TurnPlan(BaseModel):
    threads: list[Thread] = Field(description="Private ranking, strongest first.")
    breadth: list[MapEntry] = Field(description="Private map of the member: their areas and qualities.")
    area: str = Field(description="The name of the map entry this question is on.")
    phase: Phase
    question: str
    topic: str
    ready_for_reveal: bool
    spark_id: str | None = Field(None, description="The id of the spark this question works from, if any.")


def _fit_text(text: str) -> str:
    """A chapter's text as one paragraph, cut back to its last whole sentence that fits. One long sentence
    stays whole, since cutting it would leave half a thought under the member's name."""
    text = " ".join(text.split())
    if len(text) <= MAX_TEXT:
        return text
    ends = [m.end() for m in re.finditer(r"[.!?](?=\s|$)", text[: MAX_TEXT + 1])]
    return text[: ends[-1]] if ends else text


ChapterText = Annotated[str, AfterValidator(_fit_text)]


class _Chapter(BaseModel):
    title: str
    text: ChapterText
    quotes: list[str]


class _Draft(BaseModel):
    pool: list[_Chapter]
    blurb: str


class _Material(BaseModel):
    conversation: str = Field(description="A few words naming it.")
    quote: str = Field(description="One passage copied exactly from the member's answers.")


class _Titles(BaseModel):
    material: list[_Material] = Field(description="The distinct conversations that could each be a chapter.")
    titles: list[TitleOption]


class _FinishedChapter(BaseModel):
    pool_id: str
    title: str
    text: ChapterText


class _Finished(BaseModel):
    chapters: list[_FinishedChapter]
    blurb: str


class _Blurb(BaseModel):
    blurb: str


class _Change(BaseModel):
    kind: Literal["new", "improve"]
    chapter_id: str | None
    title: str
    text: ChapterText
    quotes: list[str]
    note: str
    position: int | None = Field(
        None, description="Where a new chapter goes, 1 being first. Null means last."
    )


class _Revision(BaseModel):
    changes: list[_Change]
    blurb: str


async def next_turn(
    claude: Claude,
    *,
    turns: list[Turn],
    resume_text: str | None,
    sparks: list[dict] | None = None,
    more_material: bool = False,
    threads: list[Thread] | None = None,
    asking: str | None = None,
    opened: str | None = None,
    skipped: list[str] | None = None,
    breadth: list[MapEntry] | None = None,
) -> NextTurn:
    """The Librarian's next question, given every turn so far. `more_material` means a draft has just
    found too little, so the interview carries on past its usual limits. `threads` is the ranking the
    last question was chosen by: the question call keeps its own state, with no second pass beside it.
    `asking` is a question the member is answering right now: the question is then written ahead, to follow
    it whatever they say. `opened` is the area of life the fixed first question opened, `skipped` those of the
    fixed questions the member skipped. `breadth` is the map of the member from the question before."""
    plan = await plan_turn(
        claude,
        turns=turns,
        resume_text=resume_text,
        sparks=sparks,
        more_material=more_material,
        threads=threads,
        asking=asking,
        opened=opened,
        skipped=skipped,
        breadth=breadth,
    )
    return NextTurn(
        question=plan.question,
        phase=plan.phase,
        ready_for_reveal=plan.ready_for_reveal,
        topic=plan.topic,
        spark_id=plan.spark_id,
        threads=plan.threads,
        breadth=plan.breadth,
        area=plan.area.strip() or None,
    )


async def plan_turn(
    claude: Claude,
    *,
    turns: list[Turn],
    resume_text: str | None,
    sparks: list[dict] | None = None,
    more_material: bool = False,
    threads: list[Thread] | None = None,
    asking: str | None = None,
    opened: str | None = None,
    skipped: list[str] | None = None,
    breadth: list[MapEntry] | None = None,
) -> TurnPlan:
    """next_turn plus the private thread ranking, which the evals read."""
    blocks = _turn_blocks(
        turns, resume_text, sparks, more_material, threads, asking, opened, skipped, breadth
    )
    plan = await _ask(claude, "interview/interviewer", blocks, TurnPlan, QUESTION_EFFORT)
    answered = sum(1 for turn in turns if turn.answer.strip())
    stop = at_stop(turns)
    # `more_material` holds the close even at the stop: nothing yet can ground a chapter (Josef, 2026-12-07).
    may_close = answered >= MIN_ANSWERS and not more_material
    honored = may_close and (stop or material_holds(plan.threads, turns))
    if asking is None and plan.ready_for_reveal and not honored:
        # It called the book where it can't end: its closing line can't stand in for a question, so it's asked
        # once more, told only the fact (never the floor as a number, never a push either way).
        note = not_grounded(plan.threads, turns) if may_close else TOO_EARLY
        blocks[-1] = {**blocks[-1], "text": blocks[-1]["text"] + note}
        plan = await _ask(claude, "interview/interviewer", blocks, TurnPlan, QUESTION_EFFORT)

    if not turns or asking is not None:
        # Written ahead only in the Sweep, and the first question is always one.
        plan.phase = "sweep"
        if asking is not None:
            # Never a close: the answer it follows isn't in yet.
            plan.ready_for_reveal = False
            return plan
    if stop:
        # The hard stop: with MIN_ANSWERS the book is written from what's there, whatever the threads hold.
        plan.ready_for_reveal = may_close
    else:
        # Before it, the interview ends only on material that can carry a whole book.
        plan.ready_for_reveal = plan.ready_for_reveal and may_close and material_holds(plan.threads, turns)
    if more_material:
        plan.phase = "dig"
    return plan


TOO_EARLY = "\n\nThe interview can't end yet. Set ready_for_reveal to false and ask the next question."


def not_grounded(threads: list[Thread], turns: list[Turn]) -> str:
    """What the code found missing in the candidate chapters it was asked to close on: facts, not a nudge."""
    gaps = [
        f"{thread.thread}: {problem or 'no moment yet'}"
        for thread, problem in grounding(threads, turns)
        if problem or not thread.has_moment
    ]
    return (
        f"\n\nNot a book yet: a book needs {MIN_CHAPTERS} candidate chapters with a moment and a quote of the "
        f"member's own, and one more with a quote, each from a passage of its own. "
        + ("Missing: " + "; ".join(gaps) + ". " if gaps else "")
        + "Set ready_for_reveal to false and ask the next question."
    )


def at_stop(turns: list[Turn]) -> bool:
    """Whether the first interview has reached its hard stop. With fewer than MIN_ANSWERS it goes on past it."""
    return _questions_asked(turns) >= MAX_QUESTIONS or len(turns) >= MAX_TURNS


def quotable(turns: list[Turn]) -> bool:
    """Whether any answer is long enough to hold a grounding quote. Without one, no chapter can be written."""
    return any(len(turn.answer.split()) >= MIN_QUOTE_WORDS for turn in turns)


def material_holds(threads: list[Thread], turns: list[Turn]) -> bool:
    """Whether the interviewer's own threads can carry a book: MIN_CHAPTERS with a moment, and SPARE_CANDIDATES
    more with a quote, each on a passage of the member's that is checked here and grounds no other thread."""
    solid, spare = _grounded_candidates(threads, turns)
    return solid >= MIN_CHAPTERS and solid + spare >= MIN_CHAPTERS + SPARE_CANDIDATES


def _grounded_candidates(threads: list[Thread], turns: list[Turn]) -> tuple[int, int]:
    """How many threads stand on a checked passage of their own: with a moment, and without one yet."""
    grounded = [thread for thread, problem in grounding(threads, turns) if problem is None]
    solid = sum(thread.has_moment for thread in grounded)
    return solid, len(grounded) - solid


def grounding(threads: list[Thread], turns: list[Turn]) -> list[tuple[Thread, str | None]]:
    """Each thread with why its quote doesn't ground it, or None if it does: found word for word in one answer,
    long enough, and on a passage no other thread already stands on. Threads with a moment claim passages first."""
    used: set[str] = set()
    checked = []
    for thread in sorted(threads, key=lambda t: not t.has_moment):
        quote = thread.quote.strip()
        if not quote:
            checked.append((thread, "no quote yet"))
        elif len(_normalize(quote).split()) < MIN_QUOTE_WORDS:
            checked.append((thread, "its quote is too short"))
        elif not grounded_quotes([quote], turns):
            checked.append((thread, "its quote isn't word for word in one of their answers"))
        elif not _unused([quote], used):
            checked.append((thread, "its quote is another thread's"))
        else:
            used.add(_normalize(quote))
            checked.append((thread, None))
    return checked


def _never(_text: str) -> bool:
    return False


async def write_titles(
    claude: Claude,
    *,
    turns: list[Turn],
    leaks: Callable[[str], bool] = _never,
    min_chapters: int = MIN_CHAPTERS,
) -> list[TitleOption]:
    """Three titles that read the member's material differently (§9.4), from the interview alone, so they
    come before the pool. The call first names the distinct conversations the answers hold, each on a passage
    of theirs checked here: fewer than MIN_CHAPTERS is asked again once, then fewer than `min_chapters` raises
    NotEnoughMaterial before any title is shown, the gate that keeps a thin pool from turning up after the
    titles. A first book passes MIN_SHORT_CHAPTERS, so it is never refused. One retry for a leak or a short
    list."""
    content = f"{_transcript(turns)}\n\nName the material, then write the three titles."
    grounded = 0
    for attempt in range(2):
        raw = await _ask(claude, "interview/titles", content, _Titles, TITLE_EFFORT)
        used: set[str] = set()
        for item in raw.material:
            # One passage grounds one conversation, as in the pool.
            quotes = _unused(grounded_quotes([item.quote], turns), used)
            used |= {_normalize(quote) for quote in quotes}
        grounded = len(used)
        titles = [t for t in raw.titles if not leaks(f"{t.title} {t.why}") and len(t.title) <= MAX_BOOK_TITLE]
        if grounded >= MIN_CHAPTERS and len(titles) >= 3:
            return [t.model_copy(update={"title": _sentence_case(t.title, turns)}) for t in titles[:3]]
        if attempt == 0 and len(raw.material) < MIN_CHAPTERS and len(titles) >= 3:
            # The model itself found too little: asking again can't add answers.
            break
    if grounded >= min_chapters and len(titles) >= 3:
        # A shorter book: the titles read what's there.
        return [t.model_copy(update={"title": _sentence_case(t.title, turns)}) for t in titles[:3]]
    if grounded < min_chapters:
        raise NotEnoughMaterial("The answers don't yet hold enough distinct chapters.")
    raise ValueError("The titles weren't usable.")


async def draft_book(
    claude: Claude,
    *,
    turns: list[Turn],
    leaks: Callable[[str], bool] = _never,
    spark_titles: list[str] | None = None,
    titles: list[TitleOption] | None = None,
    min_chapters: int = MIN_CHAPTERS,
) -> Draft:
    """One shared pool of grounded chapters and a back-cover blurb; `titles` (from write_titles) are kept on
    it. A chapter that fails a check (`leaks`, a term from outside the member's answers; a number they never
    said; talk of the book or the call) is dropped. The call is asked again once only if fewer than
    MIN_CHAPTERS survive or the blurb fails; then a pool of `min_chapters` or more is kept (a first book's
    shorter book). Raises NotEnoughMaterial if fewer survive, because then only more answers can help."""
    content = f"{_transcript(turns)}\n\nDraft the pool of chapters and the blurb."
    pool: list[DraftChapter] = []
    for _ in range(2):
        raw = await _ask(claude, "interview/draft", content, _Draft, BOOK_EFFORT)
        # A chapter that fails a check is dropped, not the whole draft: asking again costs about 30 s, and it
        # only pays when too few chapters survive or the blurb fails.
        pool = []
        used: set[str] = set()
        for chapter in raw.pool:
            # A quote grounds only one chapter: three chapters on one sentence are one chapter.
            quotes = _unused(grounded_quotes(chapter.quotes, turns), used)
            if (
                quotes
                and not _chapter_problems(chapter.title, chapter.text, turns, leaks)
                and not _too_close_to_a_spark(chapter.title, spark_titles)
            ):
                used |= {_normalize(quote) for quote in quotes}
                pool.append(
                    DraftChapter(id=str(uuid4()), title=chapter.title, text=chapter.text, quotes=quotes)
                )
        blurb = _usable_blurb(raw.blurb)
        if blurb and leaks(blurb):
            blurb = None
        if len(pool) >= MIN_CHAPTERS and blurb:
            return Draft(pool=pool, titles=titles or [], blurb=blurb)
    if len(pool) >= min_chapters and blurb:
        return Draft(pool=pool, titles=titles or [], blurb=blurb)
    if len(pool) < min_chapters:
        raise NotEnoughMaterial("The draft didn't have enough grounded chapters.")
    raise ValueError("The draft didn't have a blurb.")


async def finish_book(
    claude: Claude,
    *,
    turns: list[Turn],
    draft: Draft,
    leaks: Callable[[str], bool] = _never,
    spark_titles: list[str] | None = None,
) -> FinishedBook:
    """The one inside of the book (Josef, 2026-12-07): up to 5 chapters from the pool, usually 3 and fewer
    when the rest repeat each other, in reading order, and the blurb rewritten for them. Written once, while the member chooses among the three titles, so it reads
    right under any of them; a title only ever swaps the cover's words. Anything that fails a check falls
    back to the pool's own text."""
    pool = {chapter.id: chapter for chapter in draft.pool}
    titles = [option.title for option in draft.titles]
    listing = json.dumps([{"pool_id": c.id, "title": c.title, "text": c.text} for c in draft.pool], indent=1)
    offered = "\n".join(f"- {title}" for title in titles)
    content = (
        f"{_transcript(turns)}\n\n<pool>\n{listing}\n</pool>\n\n"
        f"<titles>\n{offered}\n</titles>\n\nFinish the inside of the book."
    )

    def echoes(chapter_title: str) -> bool:
        return any(_echoes_title(chapter_title, title) for title in titles)

    raw = await _ask(claude, "interview/finish", content, _Finished, BOOK_EFFORT)
    if any(_chapter_problems(c.title, c.text, turns, leaks) for c in raw.chapters) or leaks(raw.blurb):
        raw = await _ask(claude, "interview/finish", content, _Finished, BOOK_EFFORT)
    elif any(echoes(c.title) for c in raw.chapters):
        again = (
            f"{content}\n\nNo chapter may be titled the same as any of the three titles, or nearly: retitle "
            "that chapter."
        )
        raw = await _ask(claude, "interview/finish", again, _Finished, BOOK_EFFORT)

    chapters: list[DraftChapter] = []
    for chosen in raw.chapters:
        source = pool.get(chosen.pool_id)
        if source and all(c.id != source.id for c in chapters):
            unusable = (
                bool(_chapter_problems(chosen.title, chosen.text, turns, leaks))
                or _too_close_to_a_spark(chosen.title, spark_titles)
                # The pool's own title, unless that one echoes a title too.
                or (echoes(chosen.title) and not echoes(source.title))
            )
            chapters.append(
                source
                if unusable
                else DraftChapter(id=source.id, title=chosen.title, text=chosen.text, quotes=source.quotes)
            )
    # The pick stands, however short: a chapter left out for repeating another stays out, and a book of one
    # or two chapters is a whole book (Josef, 2026-12-08). Only a pick with nothing usable in it falls back
    # to the pool, in pool order.
    if not chapters:
        chapters = draft.pool[:MIN_CHAPTERS]
    # An unusable blurb falls back to the draft's, which is grounded in the same interview.
    blurb = _usable_blurb(raw.blurb)
    if not blurb or leaks(blurb):
        blurb = draft.blurb
    return FinishedBook(chapters=chapters[:MAX_CHAPTERS], blurb=blurb)


async def write_blurb(
    claude: Claude, *, turns: list[Turn], chapters: list[DraftChapter], leaks: Callable[[str], bool] = _never
) -> str:
    """A fresh back-cover blurb for these chapters, after a change to what the book covers."""
    listing = json.dumps([{"title": c.title, "text": c.text} for c in chapters], indent=1)
    content = (
        f"{_transcript(turns)}\n\n<book_chapters>\n{listing}\n</book_chapters>\n\n"
        "Write the back-cover blurb for this book."
    )
    for _ in range(2):
        raw = await _ask(claude, "interview/blurb", content, _Blurb, BOOK_EFFORT)
        blurb = _usable_blurb(raw.blurb)
        if blurb and not leaks(blurb):
            return blurb
    raise ValueError("The blurb was empty, too long or carried a term the member never said.")


def text_problems(text: str, turns: list[Turn], leaks: Callable[[str], bool] = _never) -> list[str]:
    """What the code can check of a chapter's public words. A number the member never said is the invented
    claim that's easiest to catch."""
    problems = []
    said = " ".join(turn.answer for turn in turns)
    for number in sorted(
        set(re.findall(r"\d+(?:[.,]\d+)?", text)) - set(re.findall(r"\d+(?:[.,]\d+)?", said))
    ):
        problems.append(f"the member never said the number {number}")
    # "a call" is framing unless the member said it themselves ("I got a call from the plant").
    for found in _FRAMING.finditer(text):
        if not re.search(rf"\b{re.escape(found.group(0))}\b", said, re.I):
            problems.append(f"it talks about the book or the reader ({found.group(0)!r})")
            break
    if leaks(text):
        problems.append("it uses a term the member never said")
    return problems


def _chapter_problems(title: str, text: str, turns: list[Turn], leaks: Callable[[str], bool]) -> list[str]:
    return (
        text_problems(text, turns, leaks)
        + (["its title uses a term the member never said"] if leaks(title) else [])
        + ([f"its title is over {MAX_CHAPTER_TITLE} characters"] if len(title) > MAX_CHAPTER_TITLE else [])
    )


async def next_adding_turn(
    claude: Claude,
    *,
    turns: list[Turn],
    round_start: int,
    chapters: list[DraftChapter],
    sparks: list[dict],
    off_limits: list[dict] | None = None,
    left_open: list[MapEntry] | None = None,
) -> AddingTurn:
    """The next question of a round of adding to a book on the shelf, or the end of the round. `left_open` is
    what the first interview's map kept for next time when it called the book."""
    new = turns[round_start:]
    answered = sum(1 for turn in new if not _skipped(turn))
    # At the limit there's nothing to ask Claude, so nothing is spent.
    if answered >= MAX_ADDING_ANSWERS or len(new) >= MAX_ADDING_TURNS:
        return AddingTurn(question="", topic="what you've just added", done=True)
    plan = await _ask(
        claude,
        "interview/adding",
        _adding_blocks(turns, round_start, chapters, sparks, off_limits, left_open),
        AddingTurn,
        QUESTION_EFFORT,
    )
    if plan.done and answered > 0:
        return plan.model_copy(update={"question": ""})
    if not plan.question.strip():
        raise ValueError("The adding round has to ask something before it can end.")
    return plan.model_copy(update={"done": False})


async def revise_book(
    claude: Claude,
    *,
    turns: list[Turn],
    round_start: int,
    chapters: list[DraftChapter],
    blurb: str | None,
    off_limits: list[dict] | None = None,
    member_names: list[str] | None = None,
    spark_titles: list[str] | None = None,
    leaks: Callable[[str], bool] = _never,
) -> Revision:
    """Proposed changes to the book from the round's answers. Grounding is checked here: a change
    must quote the member verbatim, and at least once from this round. An empty list is a real
    result: a thin answer can earn nothing. `member_names` never reach the prompt: they're how the
    check on reading answers tells the member's name from someone else's."""
    room = max(0, MAX_BOOK_CHAPTERS - len(chapters))
    listing = json.dumps([chapter.model_dump() for chapter in chapters], indent=1)
    content = (
        f"{_transcript(turns[:round_start])}\n\n{_new_round(turns, round_start)}\n\n"
        f"<book_chapters>\n{listing}\n</book_chapters>\n\n"
        f"<current_blurb>{blurb or ''}</current_blurb>\n\n<room>{room}</room>{_off_limits_block(off_limits)}\n\n"
        "Propose the changes these new answers earn."
    )
    raw = await _ask(claude, "interview/revise", content, _Revision, BOOK_EFFORT)
    if any(_chapter_problems(c.title, c.text, turns, leaks) for c in raw.changes) or leaks(raw.blurb):
        raw = await _ask(claude, "interview/revise", content, _Revision, BOOK_EFFORT)
    by_id = {chapter.id: chapter for chapter in chapters}
    new_turns = turns[round_start:]
    others = _other_people(new_turns, member_names or [])
    changes: list[Change] = []
    used = {_normalize(quote) for chapter in chapters for quote in chapter.quotes}
    named = False
    for change in raw.changes:
        quotes = [
            q for q in grounded_quotes(change.quotes, turns) if not _names_someone(q, new_turns, others)
        ]
        new_quotes = _unused(grounded_quotes(quotes, new_turns), used)
        public = f"{change.title} {change.text}"
        said_new = grounded_quotes(change.quotes, new_turns)
        if _mentions_any(public, others) or (
            not new_quotes and any(_names_someone(quote, new_turns, others) for quote in said_new)
        ):
            named = True
            continue
        if (
            not new_quotes
            or _chapter_problems(change.title, change.text, turns, leaks)
            or _too_close_to_a_spark(change.title, spark_titles)
        ):
            continue
        current = None
        if change.kind == "improve":
            chapter = by_id.get(change.chapter_id or "")
            if chapter is None or any(c.chapter_id == chapter.id for c in changes):
                continue
            # Text that didn't change isn't a change, whatever quote it cites.
            if _normalize(change.title) == _normalize(chapter.title) and _normalize(
                change.text
            ) == _normalize(chapter.text):
                continue
            current = CurrentChapter(title=chapter.title, text=chapter.text)
            # The chapter keeps the words it stands on, plus what was added.
            quotes = [*chapter.quotes, *new_quotes]
        elif change.kind == "new" and room > 0:
            room -= 1
            quotes = _unused(quotes, used)
        else:
            continue
        used |= {_normalize(quote) for quote in quotes}
        changes.append(
            Change(
                id=str(uuid4()),
                kind=change.kind,
                chapter_id=change.chapter_id if change.kind == "improve" else None,
                title=change.title,
                text=change.text,
                quotes=quotes,
                note=PLAIN_NOTE if _PRAISE.search(change.note) else change.note,
                current=current,
                position=change.position if change.kind == "new" else None,
            )
        )
    proposed = _usable_blurb(raw.blurb) if changes else None
    if proposed and (_mentions_any(proposed, others) or leaks(proposed)):
        proposed = None
    dropped = named and not changes
    return Revision(
        changes=changes,
        blurb=proposed,
        dropped_for_names=dropped,
        dropped_words=_in_order_said(new_turns, others) if dropped else [],
    )


# The "what changed" line states the addition. Praise in it is flattery under the member's own book.
_PRAISE = re.compile(
    r"\b(great|amazing|impressive|fascinating|wonderful|powerful|compelling|richer|stronger|better|"
    r"beautiful|brilliant|vivid|excellent|sharper)\b",
    re.IGNORECASE,
)
PLAIN_NOTE = "Adds what you just said."


def _unused(quotes: list[str], used: set[str]) -> list[str]:
    return [quote for quote in quotes if _normalize(quote) not in used]


def _capitalized_words(text: str) -> set[str]:
    return set(re.findall(r"\b[A-Z][A-Za-z-]+", text))


def _other_people(new_turns: list[Turn], member_names: list[str]) -> set[str]:
    """Capitalized words in reading answers that may name someone. The member's own names don't count."""
    own = {part.casefold() for name in member_names for part in name.split()}
    words: set[str] = set()
    for turn in new_turns:
        if turn.phase == "reading":
            words |= _capitalized_words(turn.answer)
    return {w for w in words if w.casefold() not in NOT_NAMES and w.casefold() not in own}


def _in_order_said(new_turns: list[Turn], others: set[str]) -> list[str]:
    said = [
        word
        for turn in new_turns
        if turn.phase == "reading"
        for word in re.findall(r"\b[A-Z][A-Za-z-]+", turn.answer)
        if word in others
    ]
    return list(dict.fromkeys(said))


def _names_someone(quote: str, new_turns: list[Turn], others: set[str]) -> bool:
    """Whether a quote from a reading answer has a possible name in it."""
    from_reading = bool(grounded_quotes([quote], [t for t in new_turns if t.phase == "reading"]))
    return from_reading and _mentions_any(quote, others)


def _mentions_any(text: str, words: set[str]) -> bool:
    return bool(_capitalized_words(text) & words)


def _too_close_to_a_spark(title: str, spark_titles: list[str] | None) -> bool:
    return any(
        SequenceMatcher(None, title.casefold(), spark.casefold()).ratio() >= SPARK_TITLE_TOO_CLOSE
        for spark in spark_titles or []
    )


def _echoes_title(chapter_title: str, book_title: str) -> bool:
    """A chapter titled the same as its book, or with one title inside the other ("Almost nothing is
    really lost" in a book of that name): the contents page would read like a misprint."""
    chapter = " ".join(re.findall(r"[a-z0-9']+", _normalize(chapter_title)))
    book = " ".join(re.findall(r"[a-z0-9']+", _normalize(book_title)))
    if not chapter or not book:
        return False
    # Containment counts only for 3 words or more: "The line" in "Stuck with the line" is fine.
    inside = (len(book.split()) >= 3 and f" {book} " in f" {chapter} ") or (
        len(chapter.split()) >= 3 and f" {chapter} " in f" {book} "
    )
    return chapter == book or inside


def _left_open_block(left_open: list[MapEntry] | None) -> str:
    """The doors the interviewer left open when it called the book (Josef, 2026-12-09): calling it loses nothing."""
    if not left_open:
        return ""
    listed = "\n".join(f"- {entry.name}: {entry.note}" for entry in left_open)
    return f"\n\n<left_for_next_time>\n{listed}\n</left_for_next_time>"


def _off_limits_block(off_limits: list[dict] | None) -> str:
    if not off_limits:
        return ""
    return f"\n\n<off_limits>\n{json.dumps(off_limits, indent=1)}\n</off_limits>"


def _new_round(turns: list[Turn], round_start: int) -> str:
    rendered = (_render(n, turn) for n, turn in enumerate(turns, start=1) if n > round_start)
    return "\n".join(["<new_round>", *rendered, "</new_round>"])


def _threads_block(threads: list[Thread] | None, turns: list[Turn] | None = None) -> str:
    """The interviewer's own ranking from the question before, so it carries on from it, and what the code
    finds when it checks each quote against the answers: a plain fact, so its idea of how much grounded
    material it has can't drift from the check that decides whether the book holds (material_holds)."""
    if not threads:
        return ""
    listed = "\n".join(
        f"- {t.thread} ({'has a moment' if t.has_moment else 'no moment yet'}): {t.missing}"
        + (f' Their words: "{t.quote}"' if t.quote else "")
        for t in threads
    )
    checked = grounding(threads, turns or [])
    solid = [t.thread for t, problem in checked if problem is None and t.has_moment]
    spare = [t.thread for t, problem in checked if problem is None and not t.has_moment]
    failing = [f"{t.thread} ({problem})" for t, problem in checked if problem]
    facts = [
        f"Grounded, with a moment: {', '.join(solid) or 'none'}.",
        *([f"Grounded, no moment yet: {', '.join(spare)}."] if spare else []),
        *([f"Not grounded: {'; '.join(failing)}."] if failing else []),
    ]
    return (
        f"\n\n<your_threads>\n{listed}\n\nChecked against their answers: {' '.join(facts)}\n</your_threads>"
    )


def _key(name: str) -> str:
    return " ".join(name.split()).casefold()


def _breadth_block(breadth: list[MapEntry] | None, turns: list[Turn]) -> str:
    """The interviewer's map from the question before, with the questions each entry has had counted here from
    the turns (never trusted to the model), and how long the latest run on one entry is. No cap: it decides."""
    labelled = [turn for turn in turns if turn.area]
    if not breadth and not labelled:
        return ""
    asked: dict[str, int] = {}
    answered: dict[str, int] = {}
    for turn in labelled:
        asked[_key(turn.area)] = asked.get(_key(turn.area), 0) + 1
        if not _skipped(turn):
            answered[_key(turn.area)] = answered.get(_key(turn.area), 0) + 1

    def count(key: str) -> str:
        n, a = asked.get(key, 0), answered.get(key, 0)
        if n == 0:
            return "no questions yet"
        return f"{n} question{'s' * (n > 1)}" + ("" if a == n else f", {a} answered")

    lines = [
        f"- {e.name} ({e.kind}{', kept for next time' if e.next_time else ''}): {count(_key(e.name))}. {e.note}"
        for e in breadth or []
    ]
    mapped = {_key(e.name) for e in breadth or []}
    names = {_key(turn.area): turn.area for turn in labelled}
    lines += [f"- {names[key]}: {count(key)}. No longer on your map." for key in asked if key not in mapped]
    run = 0
    for turn in reversed(turns):
        if not turn.area or _key(turn.area) != _key(turns[-1].area or ""):
            break
        run += 1
    if run >= 2:
        lines.append(f"The last {run} questions in a row were on {turns[-1].area}.")
    return "\n\n<your_map>\n" + "\n".join(lines) + "\n</your_map>"


def _sparks_block(sparks: list[dict] | None) -> str:
    """Only titles of other people's chapters, as a cue. The prompts say none of it is about the member."""
    if not sparks:
        return ""
    listed = "\n".join(f"- [{spark['id']}] {spark['title']}" for spark in sparks)
    return f"\n\n<sparks>\n{listed}\n</sparks>"


def _adding_blocks(
    turns: list[Turn],
    round_start: int,
    chapters: list[DraftChapter],
    sparks: list[dict],
    off_limits: list[dict] | None = None,
    left_open: list[MapEntry] | None = None,
) -> list[dict]:
    """The book and the earlier interview, then one block per new turn with a cache breakpoint on
    the newest, so each question of the round reads what came before from the cache."""
    listing = json.dumps([{"title": c.title, "text": c.text} for c in chapters], indent=1)
    new = turns[round_start:]
    blocks = [
        {
            "type": "text",
            "text": f"<book_chapters>\n{listing}\n</book_chapters>\n\n{_transcript(turns[:round_start])}\n\n",
        },
        {"type": "text", "text": "<new_round>\n"},
    ]
    blocks += [
        {"type": "text", "text": _render(n, turn)} for n, turn in enumerate(new, start=round_start + 1)
    ]
    blocks[-1]["cache_control"] = {"type": "ephemeral"}
    answered = sum(1 for turn in new if not _skipped(turn))
    status = f"Questions answered this round: {answered}."
    if new and _skipped(new[-1]):
        status += " The member skipped the last question. Move to other ground."
    skipped = [turn.question for turn in new if _skipped(turn)]
    if skipped:
        status += " Skipped so far, so stay off these subjects: " + " | ".join(skipped)
    if len(chapters) >= MAX_BOOK_CHAPTERS:
        status += (
            " The book is at its limit of chapters. Only improve: hunt for what's thin, not for new chapters."
        )
    tail = f"{status}{_sparks_block(sparks)}{_left_open_block(left_open)}{_off_limits_block(off_limits)}"
    blocks.append({"type": "text", "text": f"</new_round>\n\n{tail}"})
    return blocks


def _sentence_case(title: str, turns: list[Turn]) -> str:
    """One case for titles on one shelf. A word stays capitalized only if the member wrote it that way
    somewhere other than the start of a sentence, which is how a name looks."""
    first, *rest = title.split()
    if sum(word[0].isupper() for word in rest) < 2:
        return title
    answers = " ".join(turn.answer for turn in turns)
    named = {_stem(w) for w in re.findall(r"(?<=[a-z,;] )[A-Z][\w'-]*", answers)}
    return " ".join([first, *(word if _stem(word) in named else word.lower() for word in rest)])


def _stem(word: str) -> str:
    """The word without a plural or possessive ending, so "Monday" names "Mondays" and "Denise's"."""
    return re.sub(r"(?:'s|s'|s)$", "", word.rstrip(".,;:!?"))


def _usable_blurb(blurb: str) -> str | None:
    """The blurb if it fits. One that runs long is cut back to its last whole sentence that fits; cutting can't add
    anything ungrounded."""
    blurb = blurb.strip()
    if len(blurb) > MAX_BLURB:
        ends = [m.end() for m in re.finditer(r"[.!?](?=\s|$)", blurb[: MAX_BLURB + 1])]
        blurb = blurb[: ends[-1]] if ends else ""
    return blurb or None


def grounded_quotes(quotes: list[str], turns: list[Turn]) -> list[str]:
    """The quotes of at least MIN_QUOTE_WORDS that appear verbatim in one of the member's answers,
    ignoring case, spacing and curly-vs-straight punctuation. Anything else may be the model's words,
    or too little to show the chapter is theirs, so it's dropped."""
    answers = [_normalize(turn.answer) for turn in turns]
    kept = []
    for quote in quotes:
        needle = _normalize(quote)
        long_enough = len(needle.split()) >= MIN_QUOTE_WORDS
        if long_enough and any(needle in answer for answer in answers) and quote.strip() not in kept:
            kept.append(quote.strip())
    return kept


_PUNCTUATION = str.maketrans(
    {"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2013": "-", "\u2014": "-"}
)


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.translate(_PUNCTUATION)).strip().strip("\"'").strip().casefold()


def _transcript(turns: list[Turn]) -> str:
    return "\n".join(
        ["<interview>", *(_render(n, turn) for n, turn in enumerate(turns, start=1)), "</interview>"]
    )


def _render(number: int, turn: Turn) -> str:
    answer = turn.answer.strip() or "(skipped)"
    return f"Q{number} [{turn.phase}]: {turn.question}\nA{number}: {answer}\n"


# Short or unsure answers are the main sign a question didn't land. A long answer that says
# "I don't know" on the way to a story isn't one.
_UNSURE = re.compile(
    r"\b(i don'?t know|idk|not sure|no idea|not really|nothing (really|much|special|interesting)"
    r"|can'?t think|nothing comes to mind|i don'?t have (anything|much|a story|one))\b",
    re.IGNORECASE,
)


def _thin(turn: Turn) -> bool:
    words = len(turn.answer.split())
    return words < SHORT_ANSWER_WORDS or (words < UNSURE_ANSWER_WORDS and bool(_UNSURE.search(turn.answer)))


def _running_thin(turns: list[Turn]) -> bool:
    # A skip says "not this ground", not "I'm unsure", so it isn't a thin answer.
    recent = [turn for turn in turns if not _skipped(turn)][-THIN_WINDOW:]
    return sum(map(_thin, recent)) >= THIN_SWITCH


def _skipped(turn: Turn) -> bool:
    return not turn.answer.strip()


def _questions_asked(turns: list[Turn]) -> int:
    return sum(1 for turn in turns if not _skipped(turn))


# How a question the member is still answering shows in the transcript of a question written ahead.
BEING_ANSWERED = "(being answered now)"


def _turn_blocks(
    turns: list[Turn],
    resume_text: str | None,
    sparks: list[dict] | None = None,
    more_material: bool = False,
    threads: list[Thread] | None = None,
    asking: str | None = None,
    opened: str | None = None,
    skipped: list[str] | None = None,
    breadth: list[MapEntry] | None = None,
) -> list[dict]:
    """The transcript as one content block per turn, with a cache breakpoint on the newest turn.
    Each request then extends the previous one's prefix, so the interview so far is read from
    the cache instead of being paid for again on every question."""
    blocks = []
    if resume_text and resume_text.strip():
        blocks.append({"type": "text", "text": f"<resume>\n{resume_text.strip()}\n</resume>\n"})
    blocks.append({"type": "text", "text": "<interview>\n"})
    blocks += [{"type": "text", "text": _render(n, turn)} for n, turn in enumerate(turns, start=1)]
    blocks[-1]["cache_control"] = {"type": "ephemeral"}
    if asking is not None:
        blocks.append(
            {
                "type": "text",
                "text": f"Q{len(turns) + 1} [sweep]: {asking}\nA{len(turns) + 1}: {BEING_ANSWERED}\n",
            }
        )
    status = _status(
        turns, more_material, threads, asking=asking, opened=opened, skipped=skipped, resume=bool(resume_text)
    )
    blocks.append(
        {
            "type": "text",
            "text": f"</interview>\n\n{status}{_sparks_block(sparks)}{_threads_block(threads, turns)}"
            f"{_breadth_block(breadth, turns)}",
        }
    )
    return blocks


def _status(
    turns: list[Turn],
    more_material: bool = False,
    threads: list[Thread] | None = None,
    *,
    asking: str | None = None,
    opened: str | None = None,
    skipped: list[str] | None = None,
    resume: bool = False,
) -> str:
    if more_material:
        return (
            "The material can't yet make three distinct chapters: too little of it is in the member's own words. "
            "Open an area not yet covered, and ask for one specific moment, told in their words."
        )
    asked = _questions_asked(turns)
    answered = sum(1 for turn in turns if turn.answer.strip())
    if not turns and asking is None:
        return "The interview is starting. Ask the first question."
    notes = []
    if asking is not None:
        notes.append(
            f"Questions asked so far: {asked + 1}. Answered: {answered}. The member is answering the last "
            "question now. Write the question that comes after it, ready before their answer is in: a Sweep "
            "question that opens a different area of their life, so it fits whatever they say. Nothing in it "
            "may depend on that answer."
        )
    else:
        notes.append(f"Questions asked so far: {asked}. Answered: {answered}.")
    if opened and len(turns) + (asking is not None) <= MIN_SWEEP + 1:
        notes.append(
            f"The first question was fixed, not yours: it opened {opened}. Open a different area, and don't reuse "
            "its wording."
        )
    if skipped:
        notes.append(
            "The member skipped fixed questions (not yours) on: "
            + "; ".join(skipped)
            + ". Don't come back to those areas in the same words."
        )
    if resume and len(turns) + (asking is not None) == 1:
        notes.append("There's a résumé: this is the question drawn from a pattern in it (see Sweep).")
    if not turns:
        return " ".join(notes)
    if _skipped(turns[-1]):
        notes.append(
            "The member skipped the last question. Move to other ground: don't rephrase it and don't "
            "mention the skip."
        )
    elif _running_thin(turns):
        # A fact, not a mode: the interviewer decides what to do about it (see Reframe).
        notes.append("Answers are running thin: most of the last few were short or unsure.")
    skipped = [turn.question for turn in turns if _skipped(turn)]
    if skipped:
        notes.append("Skipped so far, so stay off these subjects: " + " | ".join(skipped))
    if at_stop(turns) and answered >= MIN_ANSWERS:
        notes.append("That is the limit: set ready_for_reveal to true and close.")
    elif answered + 1 >= MIN_ANSWERS and (asked + 1 >= MAX_QUESTIONS or len(turns) + 1 >= MAX_TURNS):
        # The ceiling, as a plain fact on the last question only, so it can close gracefully.
        notes.append("This is the last question you can ask.")
    return " ".join(notes)


async def _ask[T: BaseModel](
    claude: Claude, prompt: str, content: str | list[dict], model: type[T], effort: str
) -> T:
    response = await claude.create(
        max_tokens=MAX_TOKENS,
        system=load_prompt(prompt),
        thinking={"type": "adaptive"},
        output_config={
            "effort": effort,
            "format": {"type": "json_schema", "schema": transform_schema(model)},
        },
        messages=[{"role": "user", "content": content}],
    )
    return model.model_validate_json(text_of(response))
