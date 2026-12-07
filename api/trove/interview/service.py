"""The `interviews` collection and the interview's steps, from the first question to the shelf.

The engine (`engine.py`) writes questions and books; this module keeps the state, saves after every
answer, and checks each step happens in order.
"""

import asyncio
import base64
import binascii
import contextlib
import hashlib
import io
import json
import logging
import re
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import anthropic
from fastapi import BackgroundTasks, HTTPException
from pymongo import ASCENDING, DESCENDING, ReturnDocument
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import DuplicateKeyError
from pypdf import PdfReader
from starlette.concurrency import run_in_threadpool

from trove.ai.client import Claude, ClaudeRefused, ai_not_set_up
from trove.ai.usage import BudgetExceeded
from trove.auth.service import full_names_of, on_account_deleted
from trove.books import service as books
from trove.books.models import MyBookResponse
from trove.checkouts import service as checkouts
from trove.core.config import get_settings
from trove.interview import engine, librarian, resume_terms, silence
from trove.interview.engine import Change, Draft, DraftChapter, Turn
from trove.interview.librarian import Entry, Mark
from trove.interview.models import (
    AnsweredTurn,
    FinalNotesResponse,
    InterviewResponse,
    LibrarianState,
    MarksDelta,
    NextQuestionResponse,
    NotebookDelta,
    NotesRequest,
    NotesResponse,
    Question,
    ReadingQuestionResponse,
    SparkResponse,
)

# After this many answers the member may say "I've said enough" (docs/trove.md §4).
EXIT_AFTER_ANSWERS = 6
# The stages with a question waiting for an answer.
ASKING_STAGES = ("interviewing", "adding")
MAX_RESUME_PAGES = 20
# Enough to shape questions; a résumé is a page or two.
MAX_RESUME_CHARS = 20_000
# An abandoned interview's résumé text goes this long after the last activity (decisions.md, row 13).
RESUME_TEXT_DAYS = 30
# After a draft finds too little, this many more answers before another one is worth paying for.
MORE_ANSWERS_BEFORE_REDRAFT = 2
# "Most of the way there" shows at this many answers, a little before Shape. The scripted interview is
# shorter than a real one, so it says so sooner.
NEARLY_DONE_ANSWERS = 6
NEARLY_DONE_ANSWERS_SCRIPTED = 5
# Unused sparks a member may keep (docs/review/decisions.md, row 5).
MAX_UNUSED_SPARKS = 12
# Sparks a round can work from, so it never turns into a list of other people's titles.
MAX_SPARKS_PER_ROUND = 3
READING_QUESTION = "What did they ask you about that surprised you?"
# Older reading questions go away on their own, as quietly as a dismissal.
READING_QUESTION_DAYS = 14
# Writing changes that hasn't finished by now died with the server, so it counts as failed.
WRITING_TIMEOUT = timedelta(minutes=5)
SPARK_REDACTED = "that topic"

logger = logging.getLogger(__name__)


async def ensure_indexes(database: AsyncDatabase) -> None:
    # One interview per member, even if two starts arrive at the same moment.
    await database.interviews.create_index("user_id", unique=True, name="interviews_user_unique")
    # MongoDB deletes the document itself, so an abandoned résumé goes without anyone coming back.
    await database.resume_texts.create_index(
        "last_activity_at", expireAfterSeconds=RESUME_TEXT_DAYS * 86400, name="resume_texts_expire"
    )
    await database.sparks.create_index(
        [("user_id", ASCENDING), ("chapter_id", ASCENDING)], unique=True, name="sparks_user_chapter_unique"
    )
    # One question per reading, however many times the meeting is confirmed.
    await database.reading_questions.create_index(
        "checkout_id", unique=True, name="reading_questions_checkout_unique"
    )
    await database.reading_questions.create_index("author_id", name="reading_questions_author")


class StaleQuestion(Exception):
    """The answer or skip names a question that isn't the one waiting. Nothing was saved."""

    detail = "That isn't the question waiting for an answer."

    def __init__(self, interview: dict, *, already_saved: bool):
        self.interview = interview
        self.already_saved = already_saved


def _already_saved(interview: dict, question_id: str | None, text: str) -> bool:
    """Whether this exact answer to this question is the one saved last. Then a lost reply is all that
    went wrong. Anything else means these words were not saved."""
    turns = interview["turns"]
    return bool(
        question_id
        and turns
        and interview.get("last_question_id") == question_id
        and turns[-1]["answer"] == text.strip()
    )


def check_question(interview: dict, question_id: str | None, text: str) -> None:
    current = interview.get("current")
    if question_id is not None and (current is None or current.get("question_id", "") != question_id):
        raise StaleQuestion(interview, already_saved=_already_saved(interview, question_id, text))


def conflict(detail: str) -> HTTPException:
    return HTTPException(status_code=409, detail=detail)


def answered_count(interview: dict) -> int:
    return sum(1 for turn in interview["turns"] if turn["answer"].strip())


def needs_more_material(interview: dict) -> bool:
    thin_at = interview.get("thin_at")
    return thin_at is not None and answered_count(interview) < thin_at + MORE_ANSWERS_BEFORE_REDRAFT


def _last_reading_answer(interview: dict) -> str | None:
    answers = [turn["answer"] for turn in interview["turns"] if turn["phase"] == "reading"]
    return answers[-1] if answers else None


def interview_view(interview: dict, book: dict | None = None) -> InterviewResponse:
    """`book` is the member's book, if the interview has made one; its blurb is the current one."""
    current = interview.get("current")
    stage = interview["stage"]
    ready = interview.get("ready_for_reveal", False)
    # A skip is saved as a turn with no answer. It unlocks nothing, and it's never counted or shown.
    answered = answered_count(interview)
    proposal = interview.get("proposal")
    needs_more = stage == "interviewing" and needs_more_material(interview)
    if stage == "adding":
        new = interview["turns"][interview["round_start"] :]
        can_finish = any(turn["answer"].strip() for turn in new)
    elif stage == "revising":
        can_finish = revision_status(interview) == "failed"
    elif stage == "drafting":
        can_finish = write_state(interview) == "failed"
    else:
        can_finish = stage == "interviewing" and not needs_more and (ready or answered >= EXIT_AFTER_ANSWERS)
    selection_status, selection_blurb = selection_blurb_state(proposal)
    dropped = interview.get("dropped_for_names", False)
    return InterviewResponse(
        stage=stage,
        question=Question(
            question_id=current.get("question_id", ""),
            text=_question_text(current),
            phase=current["phase"],
            builds_on=current.get("builds_on"),
        )
        if current
        else None,
        topic=interview.get("topic"),
        has_answers=answered > 0,
        can_finish=can_finish,
        ready_for_reveal=ready,
        needs_more=needs_more,
        closing_line=interview.get("closing_line")
        if stage == "drafting" or (stage == "interviewing" and ready)
        else None,
        nearly_done=nearly_done(interview, answered),
        at_limit=needs_more and current is None and len(interview["turns"]) >= engine.MAX_TURNS,
        titles=interview["draft"]["titles"]
        if stage in ("choosing", "finishing", "reviewing") and interview.get("draft")
        else None,
        blurb=book.get("blurb") if book else (interview.get("draft") or {}).get("blurb"),
        step_status=write_state(interview) if stage in ("drafting", "finishing") else None,
        chosen_title=interview.get("chosen_title") if stage == "finishing" else None,
        revision_status=revision_status(interview) if stage == "revising" else None,
        approved_changes=proposal.get("choices") if proposal else None,
        selection_blurb_status=selection_status,
        selection_blurb=selection_blurb,
        changes=[Change.model_validate(change) for change in proposal["changes"]] if proposal else None,
        proposed_blurb=proposal["blurb"] if proposal else None,
        nothing_new=interview.get("nothing_new", False),
        dropped_for_names=dropped,
        reading_question_id=interview.get("reading_question_id") if dropped else None,
        reading_answer=_last_reading_answer(interview) if dropped else None,
        dropped_words=interview.get("dropped_words", []) if dropped else None,
        librarian=librarian_view(interview) if stage in ASKING_STAGES else None,
        sign_off=interview.get("sign_off") if stage == "reviewing" else None,
        book_id=book["_id"] if book else None,
        design=book.get("design")
        if book
        else interview.get("chosen_design")
        if stage == "finishing"
        else None,
    )


def _timed_out(started: datetime) -> bool:
    started = started if started.tzinfo else started.replace(tzinfo=UTC)
    return datetime.now(UTC) - started > WRITING_TIMEOUT


def write_state(interview: dict) -> str:
    """`write_status`, with writing that died with the server counted as failed."""
    status = interview.get("write_status") or "failed"
    return "failed" if status == "writing" and _timed_out(interview["updated_at"]) else status


def revision_status(interview: dict) -> str:
    return "ready" if interview.get("proposal") else write_state(interview)


def selection_blurb_state(proposal: dict | None) -> tuple[str | None, str | None]:
    """The state of the back cover written for the saved choices, and its text once it's usable."""
    selection = (proposal or {}).get("selection")
    if not selection:
        return None, None
    if selection["approved"] != proposal.get("choices"):
        return "stale", None
    status = selection["status"]
    if status == "writing" and _timed_out(selection["started_at"]):
        return "failed", None
    return status, selection["blurb"] if status == "ready" else None


def _question_text(current: dict) -> str:
    """The waiting question as shown. Interviews saved before the playback was removed may still be
    waiting on "Is this you?" with a playback beside it: shown together, it reads as one question."""
    playback = current.get("playback")
    return f"{playback} {current['question']}" if playback else current["question"]


def nearly_done(interview: dict, answered: int) -> bool:
    if interview["stage"] != "interviewing" or (interview.get("current") or {}).get("phase") == "shape":
        return False
    scripted = get_settings().ai_mode == "scripted"
    return answered >= (NEARLY_DONE_ANSWERS_SCRIPTED if scripted else NEARLY_DONE_ANSWERS)


async def current_view(
    database: AsyncDatabase, user: dict, claude: Claude | None, background: BackgroundTasks
) -> InterviewResponse | None:
    interview = await database.interviews.find_one({"user_id": user["_id"]})
    if interview is None:
        # Not started yet is an answer, not an error: a new member's page asks this on every visit.
        return None
    failed = (
        revision_status(interview) == "failed"
        if interview["stage"] == "revising"
        else interview["stage"] in WRITERS and write_state(interview) == "failed"
    )
    if claude and failed and not interview.get("write_retried"):
        # The member came back to a failed write: try once more without asking them to.
        interview = await restart_writing(database, claude, interview, background)
    return await view_with_book(database, interview)


async def view_with_book(database: AsyncDatabase, interview: dict) -> InterviewResponse:
    """The view, with the member's book once the interview has made one (its blurb is the current one)."""
    in_book = interview["stage"] in BOOK_STAGES
    book = await books.get_book_of(database, interview["user_id"]) if in_book else None
    return interview_view(interview, book)


# Stages from which the interview has made the member's book (it is reviewed, done or growing).
BOOK_STAGES = ("reviewing", "done", "adding", "revising")


async def has_open_interview(database: AsyncDatabase, user_id: str) -> bool:
    """Whether the member has started an interview that hasn't made their book yet, for other features
    (the shelf asks this to say "continue" rather than "create")."""
    open_interview = await database.interviews.find_one(
        {"user_id": user_id, "stage": {"$nin": list(BOOK_STAGES)}}, {"_id": 1}
    )
    return open_interview is not None


async def get_interview(database: AsyncDatabase, user_id: str) -> dict:
    interview = await database.interviews.find_one({"user_id": user_id})
    if interview is None:
        raise HTTPException(status_code=404, detail="You haven't started your interview yet.")
    return interview


def read_resume(resume_pdf: str) -> str:
    """The text of a base64-encoded PDF. The file itself is never kept."""
    try:
        data = base64.b64decode(resume_pdf, validate=True)
    except binascii.Error:
        data = b""
    if not data.startswith(b"%PDF"):
        raise HTTPException(status_code=422, detail="The résumé must be a PDF.")
    try:
        reader = PdfReader(io.BytesIO(data))
        pages = reader.pages[:MAX_RESUME_PAGES]
        text = "\n".join(page.extract_text() or "" for page in pages).strip()
    except Exception:
        # Résumés are untrusted files, and a broken PDF can fail in many ways inside the parser.
        text = ""
    if not text:
        raise HTTPException(
            status_code=422, detail="We couldn't read any text in that PDF. You can start without it."
        )
    return text[:MAX_RESUME_CHARS]


async def ask_engine(call):
    """Run one engine call; a failure becomes a 502 the member can retry. Nothing saved is lost."""
    try:
        return await call
    except engine.NotEnoughMaterial:
        # Not a failure to retry: the caller asks for more answers instead.
        raise
    # ValueError covers pydantic's ValidationError.
    except (ClaudeRefused, BudgetExceeded, anthropic.APIError, ValueError) as error:
        # The member only sees "try again", so the log is the one place the real cause shows up.
        logger.warning("Interview AI call failed: %s: %s", type(error).__name__, str(error)[:300])
        raise HTTPException(
            status_code=502, detail="The Librarian couldn't answer just now. Please try again."
        ) from None


def turns_of(interview: dict) -> list[Turn]:
    return [Turn.model_validate(turn) for turn in interview["turns"]]


def _answers(interview: dict) -> list[str]:
    return [turn["answer"] for turn in interview["turns"]]


def book_turns(interview: dict) -> list[Turn]:
    """The transcript the book-writing steps read. Questions lose any term only the résumé had, so a
    résumé fact can't come through as the member's. Questions that worked from a spark lose its
    title, for the same reason."""
    turns = turns_of(interview)
    terms = resume_terms.only_in_resume(
        interview.get("resume_terms", []), _answers(interview), interview["_id"]
    )
    for turn in turns:
        turn.question = resume_terms.redact(turn.question, terms, interview["_id"])
    for title in interview.get("asked_spark_titles", []):
        # Whole words only: a title like "Time" mustn't take "sometimes" apart.
        pattern = re.compile(rf"(?<!\w){re.escape(title)}(?!\w)", re.IGNORECASE)
        for turn in turns:
            turn.question = pattern.sub(SPARK_REDACTED, turn.question)
    return turns


def leak_check(interview: dict):
    """A check for book output: does this text carry a term only the résumé had?"""
    terms = resume_terms.only_in_resume(
        interview.get("resume_terms", []), _answers(interview), interview["_id"]
    )
    return lambda text: resume_terms.mentions(text, terms, interview["_id"])


def spark_titles_of(interview: dict) -> list[str]:
    return interview.get("asked_spark_titles", [])


def off_limits_of(interview: dict) -> list[dict]:
    """What the member removed or declined. The Librarian doesn't ask about it or propose it again."""
    return [
        {"title": item["title"], "text": books.chapter_text(item)}
        for item in [*interview.get("removed_chapters", []), *interview.get("declined_changes", [])]
    ]


async def remember_removed(database: AsyncDatabase, interview_id: str, chapters: list[dict]) -> None:
    await database.interviews.update_one(
        {"_id": interview_id},
        {"$push": {"removed_chapters": {"$each": [_remembered(chapter) for chapter in chapters]}}},
    )


def _remembered(chapter: dict) -> dict:
    return {"id": chapter.get("id"), "title": chapter["title"], "text": books.chapter_text(chapter)}


async def resume_text_of(database: AsyncDatabase, interview: dict) -> str | None:
    """The résumé text, if it's still here. Reading it counts as activity, which keeps it from expiring."""
    saved = await database.resume_texts.find_one_and_update(
        {"_id": interview["_id"]}, {"$set": {"last_activity_at": datetime.now(UTC)}}
    )
    return saved["text"] if saved else None


def closing_line_of(turn: engine.NextTurn) -> str | None:
    """The Librarian's last words, if they are. At a forced limit the text can still be a question."""
    line = turn.question.strip()
    return line if line and not line.endswith("?") else None


async def write_question(
    database: AsyncDatabase, claude: Claude, interview: dict
) -> tuple[dict | None, str, bool, str | None, str | None]:
    """The next question to save, what the member was last talking about, whether that's enough, and
    the spark the question works from."""
    sparks = await spark_cues(database, interview)
    notebook = buildable_entries(interview)
    if interview["stage"] == "adding":
        book = await books.get_book_of(database, interview["user_id"])
        turn = await ask_engine(
            engine.next_adding_turn(
                claude,
                turns=turns_of(interview),
                round_start=interview["round_start"],
                chapters=[DraftChapter.model_validate(chapter) for chapter in book["chapters"]],
                sparks=sparks,
                off_limits=off_limits_of(interview),
                notebook=notebook,
            )
        )
        question = {"question": turn.question, "phase": "adding"}
        if question and not turn.done:
            question["builds_on"] = _checked_builds_on(turn.builds_on, notebook)
        return None if turn.done else question, turn.topic, turn.done, turn.spark_id, None
    turn = await ask_engine(
        engine.next_turn(
            claude,
            turns=turns_of(interview),
            resume_text=await resume_text_of(database, interview),
            sparks=sparks,
            more_material=needs_more_material(interview),
            notebook=notebook,
        )
    )
    ready = turn.ready_for_reveal
    question = None if ready else turn.model_dump(include={"question", "phase"})
    if question:
        question["builds_on"] = _checked_builds_on(turn.builds_on, notebook)
    return question, turn.topic, ready, turn.spark_id, closing_line_of(turn) if ready else None


def _round_answered(interview: dict) -> bool:
    return any(turn["answer"].strip() for turn in interview["turns"][interview["round_start"] :])


async def ask_next_question(database: AsyncDatabase, claude: Claude, interview: dict) -> dict:
    """Write the next question for an interview that is waiting for one, and save it. At the turn
    limit with too few answers for any book, it stops and lets the member decide (`at_limit`)."""
    if (
        interview["stage"] == "interviewing"
        and len(interview["turns"]) >= engine.MAX_TURNS
        and answered_count(interview) < engine.MIN_ANSWERS
        and not needs_more_material(interview)
    ):
        return await database.interviews.find_one_and_update(
            {"_id": interview["_id"]},
            {
                "$set": {
                    "thin_at": answered_count(interview),
                    "ready_for_reveal": False,
                    "updated_at": datetime.now(UTC),
                }
            },
            return_document=ReturnDocument.AFTER,
        )
    question, topic, ready, spark_id, closing_line = await write_question(database, claude, interview)
    if interview["stage"] == "adding" and ready and not _round_answered(interview):
        # A round skipped to its limit has nothing to work from: say so plainly and close it.
        return await database.interviews.find_one_and_update(
            {"_id": interview["_id"], "stage": "adding", "current": None},
            {
                "$set": {
                    "stage": "done",
                    "nothing_new": True,
                    "ready_for_reveal": False,
                    "updated_at": datetime.now(UTC),
                }
            },
            return_document=ReturnDocument.AFTER,
        ) or await get_interview(database, interview["user_id"])
    if question:
        question["question_id"] = str(uuid4())
    updated = await database.interviews.find_one_and_update(
        # Only if no other request has written the question in the meantime.
        {"_id": interview["_id"], "stage": interview["stage"], "current": None},
        {
            "$set": {
                "current": question,
                "closing_line": closing_line,
                "topic": topic,
                "ready_for_reveal": ready,
                "updated_at": datetime.now(UTC),
            }
        },
        return_document=ReturnDocument.AFTER,
    )
    if updated and spark_id and question:
        updated = await use_spark(database, updated, spark_id)
    if updated and question and question.get("builds_on"):
        updated = await mark_built_on(database, updated, question["builds_on"])
    return updated or await get_interview(database, interview["user_id"])


async def start(database: AsyncDatabase, claude: Claude, user: dict, resume_pdf: str | None) -> dict:
    # A member with a book adds to it (POST /interview/reopen). They can't start over.
    if await books.get_book_of(database, user["_id"]) is not None:
        raise conflict("You already have a book.")
    resume_text = await run_in_threadpool(read_resume, resume_pdf) if resume_pdf else None
    now = datetime.now(UTC)
    interview_id = str(uuid4())
    interview = {
        "_id": interview_id,
        "user_id": user["_id"],
        "stage": "interviewing",
        "resume_terms": resume_terms.resume_terms(resume_text, interview_id) if resume_text else [],
        "turns": [],
        "current": None,
        "topic": None,
        "ready_for_reveal": False,
        "draft": None,
        "created_at": now,
        "updated_at": now,
    }
    try:
        await database.interviews.insert_one(interview)
    except DuplicateKeyError:
        raise conflict("You've already started your interview.") from None
    if resume_text:
        await database.resume_texts.insert_one(
            {"_id": interview_id, "text": resume_text, "last_activity_at": now}
        )
    return await ask_next_question(database, claude, interview)


async def ask_again(database: AsyncDatabase, claude: Claude, user: dict) -> dict:
    """Write the waiting question if an earlier attempt failed. Does nothing if one is already there."""
    interview = await get_interview(database, user["_id"])
    if interview["stage"] not in ASKING_STAGES:
        raise conflict("The interview is over.")
    if interview["current"] is not None or interview["ready_for_reveal"]:
        return interview
    return await ask_next_question(database, claude, interview)


async def answer(
    database: AsyncDatabase,
    claude: Claude,
    user: dict,
    text: str,
    *,
    question_id: str | None = None,
) -> dict:
    """Save the answer to the waiting question, then ask the next one. `question_id` is the question
    the member was looking at: a resend after a lost response must not land on the next one."""
    interview = await get_interview(database, user["_id"])
    if interview["stage"] == "done" and question_id is not None:
        interview = await _open_for_answer(database, interview, question_id)
    check_question(interview, question_id, text)
    current = interview["current"]
    if interview["stage"] not in ASKING_STAGES or current is None:
        raise conflict("There's no question waiting for an answer.")
    turn, notebook = final_notes(interview, text)
    looking = final_look_needed(interview, claude, text, turn)
    # Saved before the next question is written, so a failure there never loses the answer.
    saved = await database.interviews.find_one_and_update(
        {"_id": interview["_id"], "stage": interview["stage"], "current": current},
        {
            "$push": {"turns": turn},
            "$set": {
                "current": None,
                "notebook": notebook,
                "last_question_id": current.get("question_id"),
                "final_look": {
                    "question_id": current.get("question_id"),
                    "status": "running" if looking else "none",
                    "at": datetime.now(UTC),
                },
                "updated_at": datetime.now(UTC),
            },
        },
        return_document=ReturnDocument.AFTER,
    )
    if saved is None:
        latest = await get_interview(database, user["_id"])
        raise StaleQuestion(latest, already_saved=_already_saved(latest, question_id, text))
    if not looking:
        return await ask_next_question(database, claude, saved)
    # The Librarian's last look at the words actually sent runs while the next question is written,
    # so a pasted or fast answer still gets its notes, and the member waits no longer for them.
    asked, _ = await asyncio.gather(
        ask_next_question(database, claude, saved),
        final_look(database, claude, interview, saved, text),
        return_exceptions=True,
    )
    if isinstance(asked, BaseException):
        raise asked
    return await get_interview(database, user["_id"])


async def _open_for_answer(database: AsyncDatabase, interview: dict, question_id: str) -> dict:
    """An answer typed on My book to the question drawn there opens the round on that question first, so it
    is saved as the round's first answer. Any other question id is left to the stale-question check. An edit
    to the book since the question was drawn doesn't matter: the answer is to the question the member saw
    (Josef, 2026-12-07), and only the next visit draws again."""
    drawn = interview.get("next_round")
    if not drawn or drawn.get("question_id") != question_id:
        return interview
    book = await books.get_book_of(database, interview["user_id"])
    if book is None or book["status"] not in books.PUBLISHED:
        return interview
    return await open_round(database, interview, drawn) or await get_interview(database, interview["user_id"])


async def skip(database: AsyncDatabase, claude: Claude, user: dict, question_id: str) -> dict:
    """Move past the waiting question, saved with an empty answer."""
    return await answer(database, claude, user, "", question_id=question_id)


async def save_last_answer(database: AsyncDatabase, interview: dict, text: str) -> dict:
    """Save what was in the field when the member chose to finish, with no question after it. Only
    if finishing is allowed with it counted, so a refused finish leaves the question waiting."""
    current = interview["current"]
    if interview["stage"] not in ASKING_STAGES or current is None:
        raise conflict("There's no question waiting for an answer.")
    turn, notebook = final_notes(interview, text)
    if not interview_view({**interview, "turns": [*interview["turns"], turn]}).can_finish:
        raise conflict("Keep going a little longer first.")
    saved = await database.interviews.find_one_and_update(
        {"_id": interview["_id"], "stage": interview["stage"], "current": current},
        {
            "$push": {"turns": turn},
            "$set": {
                "current": None,
                "notebook": notebook,
                "last_question_id": current.get("question_id"),
                "updated_at": datetime.now(UTC),
            },
        },
        return_document=ReturnDocument.AFTER,
    )
    if saved is None:
        raise conflict("That question was already answered.")
    return saved


async def finish(
    database: AsyncDatabase,
    claude: Claude,
    user: dict,
    background: BackgroundTasks,
    answer_text: str | None = None,
    question_id: str | None = None,
) -> dict:
    """End the interview and write the pool of chapters and the three titles. `answer_text` is
    saved first, so words in the field are never dropped."""
    interview = await get_interview(database, user["_id"])
    if answer_text is not None:
        check_question(interview, question_id, answer_text)
        interview = await save_last_answer(database, interview, answer_text)
    if interview["stage"] in ("adding", "revising"):
        return await finish_round(database, claude, interview, background)
    if interview["stage"] == "drafting":
        if write_state(interview) == "failed":
            return await restart_writing(database, claude, interview, background)
        return interview
    if interview["stage"] != "interviewing":
        raise conflict("The interview is already over.")
    if not interview_view(interview).can_finish:
        raise conflict("Keep going a little longer first.")
    # Below the floor a draft can't work, so don't pay for one.
    if answered_count(interview) < engine.MIN_ANSWERS:
        return await ask_for_more_material(database, claude, interview)
    moved = await database.interviews.find_one_and_update(
        {"_id": interview["_id"], "stage": "interviewing"},
        {
            "$set": {
                "stage": "drafting",
                "write_status": "writing",
                "write_retried": False,
                "updated_at": datetime.now(UTC),
            }
        },
        return_document=ReturnDocument.AFTER,
    )
    if moved is None:
        raise conflict("The interview is already over.")
    background.add_task(write_draft, database, claude, moved["_id"])
    return moved


async def _write_failed(database: AsyncDatabase, interview_id: str, stage: str) -> None:
    logger.exception("Couldn't finish the %s step for interview %s", stage, interview_id)
    await database.interviews.update_one(
        {"_id": interview_id, "stage": stage},
        {"$set": {"write_status": "failed", "updated_at": datetime.now(UTC)}},
    )


async def write_draft(database: AsyncDatabase, claude: Claude, interview_id: str) -> None:
    """Runs in the background: the pool of chapters and the three titles."""
    interview = await database.interviews.find_one({"_id": interview_id, "stage": "drafting"})
    if interview is None:
        return
    try:
        draft = await engine.draft_book(
            claude,
            turns=book_turns(interview),
            leaks=leak_check(interview),
            spark_titles=spark_titles_of(interview),
            clips=librarian.clips_of(interview.get("notebook", [])),
        )
    except engine.NotEnoughMaterial:
        with contextlib.suppress(HTTPException):  # A failed question can be asked again.
            await ask_for_more_material(database, claude, interview)
        return
    except Exception:
        await _write_failed(database, interview_id, "drafting")
        return
    updated = await database.interviews.find_one_and_update(
        {"_id": interview_id, "stage": "drafting"},
        {
            "$set": {
                "stage": "choosing",
                "draft": draft.model_dump(),
                "current": None,
                "write_status": None,
                "prepared": {},
                "prepare_status": "running",
                "prepare_started_at": datetime.now(UTC),
                "updated_at": datetime.now(UTC),
            },
            # Interviews from before résumé text had its own collection held it here.
            "$unset": {"resume_text": ""},
        },
        return_document=ReturnDocument.AFTER,
    )
    if updated is not None:
        # The interview has ended, so the résumé text goes (docs/trove.md §4).
        await database.resume_texts.delete_one({"_id": interview_id})
        await prepare_books(database, claude, updated)


# While the member reads the three titles, the book for each is finished in the background, so the one
# they pick is waiting (docs/trove.md §4). A pick waits this long for its book before writing its own.
PREPARE_WAIT_SECONDS = 90.0
PREPARE_POLL_SECONDS = 0.5


async def prepare_books(database: AsyncDatabase, claude: Claude, interview: dict) -> None:
    """Finish the book for each of the three titles. The lead title's (`titles[0]`, the Librarian's
    strongest) comes first, as most members keep it and press Open my book while the rest are written;
    the other two follow, at the same time. A title that fails is simply written when it's picked."""
    draft = Draft.model_validate(interview["draft"])

    async def prepare(index: int, title: str) -> None:
        try:
            finished = await engine.finish_book(
                claude,
                turns=book_turns(interview),
                draft=draft,
                title=title,
                leaks=leak_check(interview),
                spark_titles=spark_titles_of(interview),
            )
        except Exception:
            logger.warning("Preparing title %s failed for interview %s", index, interview["_id"])
            return
        sign_off = await sign_off_for(claude, interview, title, finished)
        await database.interviews.update_one(
            {"_id": interview["_id"]},
            {
                "$set": {
                    f"prepared.{index}": {"title": title, "book": finished.model_dump(), "sign_off": sign_off}
                }
            },
        )

    if draft.titles:
        await prepare(0, draft.titles[0].title)
    await asyncio.gather(
        *(prepare(index, option.title) for index, option in enumerate(draft.titles) if index)
    )
    await database.interviews.update_one({"_id": interview["_id"]}, {"$set": {"prepare_status": "done"}})


def _prepared(interview: dict, title: str) -> tuple[engine.FinishedBook, str | None] | None:
    for entry in (interview.get("prepared") or {}).values():
        if entry and entry.get("title") == title:
            return engine.FinishedBook.model_validate(entry["book"]), entry.get("sign_off")
    return None


async def _wait_for_prepared(
    database: AsyncDatabase, interview_id: str, title: str
) -> tuple[engine.FinishedBook, str | None] | None:
    """The book prepared for `title`, waiting for it while the preparing is still under way."""
    loop = asyncio.get_running_loop()
    deadline = loop.time() + PREPARE_WAIT_SECONDS
    while True:
        interview = await database.interviews.find_one({"_id": interview_id})
        if interview is None:
            return None
        if (found := _prepared(interview, title)) is not None:
            return found
        started = interview.get("prepare_started_at")
        if started is not None and started.tzinfo is None:
            started = started.replace(tzinfo=UTC)
        running = interview.get("prepare_status") == "running" and (
            started is not None and datetime.now(UTC) - started < timedelta(seconds=PREPARE_WAIT_SECONDS)
        )
        if not running or loop.time() >= deadline:
            return None
        await asyncio.sleep(PREPARE_POLL_SECONDS)


async def ask_for_more_material(database: AsyncDatabase, claude: Claude, interview: dict) -> dict:
    """A draft found too little, and trying again can't help. Carry on on new ground: on the waiting
    question if there is one, on a new one if not, or stop at the turn limit and let the member decide."""
    updated = await database.interviews.find_one_and_update(
        {"_id": interview["_id"], "stage": {"$in": ["interviewing", "drafting"]}},
        {
            "$set": {
                "stage": "interviewing",
                "write_status": None,
                "thin_at": answered_count(interview),
                "ready_for_reveal": False,
                "updated_at": datetime.now(UTC),
            }
        },
        return_document=ReturnDocument.AFTER,
    )
    if updated is None:
        raise conflict("The interview is already over.")
    if updated["current"] is None and len(updated["turns"]) < engine.MAX_TURNS:
        return await ask_next_question(database, claude, updated)
    return updated


async def reviewing_interview(database: AsyncDatabase, user: dict) -> dict:
    interview = await get_interview(database, user["_id"])
    if interview["stage"] != "reviewing":
        raise conflict("There's no book waiting for review.")
    return interview


async def choose_title(
    database: AsyncDatabase,
    claude: Claude,
    user: dict,
    index: int,
    background: BackgroundTasks,
    *,
    design: str | None = None,
) -> dict:
    """Choose the title, and write the book to match in the background. After a failed write this
    tries again, with whichever title (and design) is sent. The design goes on the book in the same
    write that saves it."""
    interview = await get_interview(database, user["_id"])
    failed = interview["stage"] == "finishing" and write_state(interview) == "failed"
    if interview["stage"] == "finishing" and not failed:
        return interview
    if interview["stage"] != "choosing" and not failed:
        raise conflict("There are no titles to choose from.")
    moved = await database.interviews.find_one_and_update(
        {"_id": interview["_id"], "stage": interview["stage"], "updated_at": interview["updated_at"]},
        {
            "$set": {
                "stage": "finishing",
                "chosen_title": interview["draft"]["titles"][index]["title"],
                "chosen_design": design,
                "write_status": "writing",
                "write_retried": False,
                "updated_at": datetime.now(UTC),
            }
        },
        return_document=ReturnDocument.AFTER,
    )
    if moved is None:
        return await get_interview(database, user["_id"])
    if _prepared(moved, moved["chosen_title"]) is not None:
        # The book was finished while the member read the titles: save it now and go straight to
        # review, so the pick never waits on a poll.
        await write_book(database, claude, moved["_id"])
        return await get_interview(database, user["_id"])
    background.add_task(write_book, database, claude, moved["_id"])
    return moved


async def write_book(database: AsyncDatabase, claude: Claude, interview_id: str) -> None:
    """Runs in the background: finish the book to match the chosen title, and save it as a draft."""
    interview = await database.interviews.find_one({"_id": interview_id, "stage": "finishing"})
    if interview is None:
        return
    prepared = await _wait_for_prepared(database, interview_id, interview["chosen_title"])
    if prepared is not None:
        finished, sign_off = prepared
    else:
        try:
            finished = await engine.finish_book(
                claude,
                turns=book_turns(interview),
                draft=Draft.model_validate(interview["draft"]),
                title=interview["chosen_title"],
                leaks=leak_check(interview),
                spark_titles=spark_titles_of(interview),
            )
        except Exception:
            await _write_failed(database, interview_id, "finishing")
            return
        sign_off = await sign_off_for(claude, interview, interview["chosen_title"], finished)
    # A book that already exists was made by an earlier write of this same step.
    with contextlib.suppress(books.BookExists):
        await books.create_draft_book(
            database,
            author_id=interview["user_id"],
            title=interview["chosen_title"],
            chapters=[chapter.model_dump() for chapter in finished.chapters],
            blurb=finished.blurb,
            design=interview.get("chosen_design"),
        )
    await database.interviews.update_one(
        {"_id": interview_id, "stage": "finishing"},
        {
            "$set": {
                "stage": "reviewing",
                "write_status": None,
                "sign_off": sign_off,
                "updated_at": datetime.now(UTC),
            }
        },
    )


async def own_draft(database: AsyncDatabase, user: dict, chapter_id: str) -> dict:
    book = await books.get_book_of(database, user["_id"])
    if book is None or all(chapter["id"] != chapter_id for chapter in book["chapters"]):
        raise HTTPException(status_code=404, detail="That chapter isn't in your book.")
    return book


async def remove_chapter(
    database: AsyncDatabase, claude: Claude, user: dict, chapter_id: str
) -> MyBookResponse:
    interview = await reviewing_interview(database, user)
    book = await own_draft(database, user, chapter_id)
    remaining = [DraftChapter.model_validate(c) for c in book["chapters"] if c["id"] != chapter_id]
    if len(remaining) < books.MIN_CHAPTERS:
        raise conflict(f"A book needs at least {books.MIN_CHAPTERS} chapters.")
    # The book no longer covers what it did, so the Librarian's back cover is rewritten for what's left.
    # One the member has edited is their own words, and stays as they wrote it.
    blurb = None
    if not book.get("blurb_edited"):
        blurb = await ask_engine(
            engine.write_blurb(
                claude, turns=book_turns(interview), chapters=remaining, leaks=leak_check(interview)
            )
        )
    gone = next(chapter for chapter in book["chapters"] if chapter["id"] == chapter_id)
    book = await books.remove_chapter(database, user["_id"], chapter_id, blurb=blurb)
    if book is None:
        raise conflict(f"A book needs at least {books.MIN_CHAPTERS} chapters.")
    await remember_removed(database, interview["_id"], [gone])
    return books.my_book_view(book)


async def change_title(database: AsyncDatabase, claude: Claude, user: dict, index: int) -> MyBookResponse:
    """Change to another of the three titles. The book is finished again to match, from the pool,
    without any chapter the member removed. The member's own edits to chapters may be replaced."""
    interview = await reviewing_interview(database, user)
    book = await books.get_book_of(database, user["_id"])
    if not interview.get("draft"):
        raise conflict("There are no other titles to choose from.")
    draft = Draft.model_validate(interview["draft"])
    title = draft.titles[index].title
    if title == book["title"]:
        return books.my_book_view(book)
    removed = {item.get("id") for item in interview.get("removed_chapters", [])}
    pool = [chapter for chapter in draft.pool if chapter.id not in removed]
    if len(pool) < books.MIN_CHAPTERS:
        raise conflict(f"A book needs at least {books.MIN_CHAPTERS} chapters.")
    # With nothing removed, the book prepared for that title while the member chose is still right.
    prepared = None if removed else _prepared(interview, title)
    if prepared is not None:
        finished, sign_off = prepared
    else:
        finished = await ask_engine(
            engine.finish_book(
                claude,
                turns=book_turns(interview),
                draft=draft.model_copy(update={"pool": pool}),
                title=title,
                leaks=leak_check(interview),
                spark_titles=spark_titles_of(interview),
            )
        )
        sign_off = None
    book = await books.retitle_draft(
        database,
        user["_id"],
        title=title,
        chapters=[chapter.model_dump() for chapter in finished.chapters],
        blurb=finished.blurb,
    )
    if book is None:
        raise conflict("Your book is already on the shelf.")
    await database.interviews.update_one(
        {"_id": interview["_id"]},
        {"$set": {"sign_off": sign_off or await sign_off_for(claude, interview, title, finished)}},
    )
    return books.my_book_view(book)


async def put_on_shelf(database: AsyncDatabase, user: dict) -> MyBookResponse:
    interview = await reviewing_interview(database, user)
    book = await books.put_on_shelf(database, user["_id"])
    if book is None:
        raise conflict("Your book is already on the shelf.")
    await database.interviews.update_one(
        {"_id": interview["_id"]}, {"$set": {"stage": "done", "updated_at": datetime.now(UTC)}}
    )
    return books.my_book_view(book)


# Adding to a book on the shelf (I3).


async def interview_for_book(database: AsyncDatabase, user_id: str) -> dict:
    """The member's interview. A book on the shelf with no interview behind it (seeded, say) gets
    one with empty turns, so it can be added to like any other."""
    interview = await database.interviews.find_one({"user_id": user_id})
    if interview is not None:
        return interview
    book = await books.get_book_of(database, user_id)
    if book is None or book["status"] not in books.PUBLISHED:
        raise HTTPException(status_code=404, detail="You haven't started your interview yet.")
    now = datetime.now(UTC)
    interview = {
        "_id": str(uuid4()),
        "user_id": user_id,
        "stage": "done",
        "turns": [],
        "current": None,
        "topic": None,
        "ready_for_reveal": False,
        "draft": None,
        "created_at": now,
        "updated_at": now,
    }
    with contextlib.suppress(DuplicateKeyError):
        await database.interviews.insert_one(interview)
    return await get_interview(database, user_id)


async def reopen(database: AsyncDatabase, claude: Claude, user: dict) -> dict:
    """Start a short new round of questions. The earlier turns stay as grounding material, and the
    book on the shelf doesn't change unless the member approves a change. A question My book already
    drew for this round is the one asked, so the member meets the question they saw there."""
    interview = await interview_for_book(database, user["_id"])
    if interview["stage"] == "adding":
        return interview
    if interview["stage"] == "revising":
        raise conflict("Your proposed changes are waiting for you.")
    book = await books.get_book_of(database, user["_id"])
    if interview["stage"] != "done" or book is None or book["status"] not in books.PUBLISHED:
        raise conflict("Only a book on the shelf can be added to.")
    drawn = _drawn_question(interview, book)
    opened = await open_round(database, interview, drawn)
    if opened is None:
        raise conflict("Only a book on the shelf can be added to.")
    return opened if drawn else await ask_next_question(database, claude, opened)


async def open_round(database: AsyncDatabase, interview: dict, drawn: dict | None = None) -> dict | None:
    """Move a finished interview into a new adding round, with `drawn` (from My book) as its waiting
    question if there is one. None if the interview wasn't finished any more."""
    notebook = librarian.trim_for_adding(interview.get("notebook", []))
    current = None
    if drawn:
        current = {"question": drawn["question"], "phase": "adding", "question_id": drawn["question_id"]}
        current["builds_on"] = _checked_builds_on(
            drawn.get("builds_on"), buildable_entries({"notebook": notebook})
        )
    opened = await database.interviews.find_one_and_update(
        {"_id": interview["_id"], "stage": "done"},
        {
            "$set": {
                "stage": "adding",
                "round_start": len(interview["turns"]),
                "current": current,
                "topic": drawn["topic"] if drawn else interview.get("topic"),
                "ready_for_reveal": False,
                "nothing_new": False,
                "dropped_for_names": False,
                "sparks_asked": 0,
                # The notebook comes back, trimmed to make room for new notes.
                "notebook": notebook,
                "next_round": None,
                "updated_at": datetime.now(UTC),
            }
        },
        return_document=ReturnDocument.AFTER,
    )
    if opened and current and drawn.get("spark_id"):
        opened = await use_spark(database, opened, drawn["spark_id"])
    if opened and current and current["builds_on"]:
        opened = await mark_built_on(database, opened, current["builds_on"])
    return opened


# My book's Librarian block: the question the Librarian will ask when the member steps in, with a page to
# answer it on. In an open round that's the question waiting. With none open, the first question of the
# next round is drawn ahead of time, kept on the interview as `next_round`, and asked when the round opens.


def _book_mark(book: dict, interview: dict) -> dict:
    """What a drawn question was drawn from: the book's words and the member's answers. Changed words, or
    new answers (a reader's question), draw again. A new design or a trip off the shelf and back changes
    neither, so the question shown stays the same."""
    words = [book["title"], book.get("blurb") or ""]
    words += [
        part for chapter in book["chapters"] for part in (chapter["title"], books.chapter_text(chapter))
    ]
    digest = hashlib.sha256(json.dumps(words, ensure_ascii=False).encode()).hexdigest()
    return {"words": digest, "turns": len(interview["turns"])}


def _drawn_question(interview: dict, book: dict) -> dict | None:
    drawn = interview.get("next_round")
    if drawn and drawn.get("question") and drawn.get("mark") == _book_mark(book, interview):
        return drawn
    return None


async def draw_next_round(
    database: AsyncDatabase, claude: Claude, interview: dict, book: dict
) -> dict | None:
    """The first question of the next adding round, written now with the same call and material the round
    itself would use, and kept. None if the Librarian couldn't write one; nothing is kept then."""
    notebook = buildable_entries({"notebook": librarian.trim_for_adding(interview.get("notebook", []))})
    try:
        turn = await ask_engine(
            engine.next_adding_turn(
                claude,
                turns=turns_of(interview),
                round_start=len(interview["turns"]),
                chapters=[DraftChapter.model_validate(chapter) for chapter in book["chapters"]],
                sparks=await spark_cues(database, {**interview, "sparks_asked": 0}),
                off_limits=off_limits_of(interview),
                notebook=notebook,
            )
        )
    except HTTPException:
        return None
    if turn.done or not turn.question.strip():
        return None
    drawn = {
        "question_id": str(uuid4()),
        "question": turn.question,
        "topic": turn.topic,
        "spark_id": turn.spark_id,
        "builds_on": _checked_builds_on(turn.builds_on, notebook),
        "mark": _book_mark(book, interview),
        "drawn_at": datetime.now(UTC),
    }
    # Only onto the interview it was drawn for: a round opened meanwhile keeps its own question.
    kept = await database.interviews.find_one_and_update(
        {"_id": interview["_id"], "stage": "done", "next_round": interview.get("next_round")},
        {"$set": {"next_round": drawn}},
        return_document=ReturnDocument.AFTER,
    )
    if kept is None:
        latest = await database.interviews.find_one({"_id": interview["_id"]})
        return _drawn_question(latest, book) if latest and latest["stage"] == "done" else None
    return drawn


async def next_question(
    database: AsyncDatabase, claude: Claude | None, user: dict
) -> NextQuestionResponse | None:
    """The question My book shows, or None when there isn't one to show: no book on the shelf, a draft, a
    round being written up or changes waiting, no AI set up, or the Librarian failing to write one. Drawn
    once and kept until it's answered or the book changes; a member without a shelved book costs nothing."""
    book = await books.get_book_of(database, user["_id"])
    if book is None or book["status"] not in books.PUBLISHED:
        return None
    interview = await database.interviews.find_one({"user_id": user["_id"]})
    if interview is not None and interview["stage"] == "adding":
        current = interview["current"]
        if current is None:
            return None
        return NextQuestionResponse(
            question_id=current["question_id"], question=current["question"], round_open=True
        )
    if interview is not None and interview["stage"] != "done":
        return None
    drawn = _drawn_question(interview, book) if interview else None
    if drawn is None:
        if claude is None:
            return None
        interview = interview or await interview_for_book(database, user["_id"])
        if interview["stage"] != "done":
            return None
        drawn = await draw_next_round(database, claude, interview, book)
    if drawn is None:
        return None
    return NextQuestionResponse(
        question_id=drawn["question_id"], question=drawn["question"], round_open=False
    )


async def finish_round(
    database: AsyncDatabase, claude: Claude, interview: dict, background: BackgroundTasks
) -> dict:
    """Move to revising and write the proposed changes in the background, so the member can leave.
    GET /interview reports `revision_status`."""
    if interview["stage"] == "revising":
        status = revision_status(interview)
        if status == "ready":
            raise conflict("Your proposed changes are waiting for you.")
        if status == "writing":
            return interview
        return await restart_writing(database, claude, interview, background)
    if not interview_view(interview).can_finish:
        raise conflict("Answer at least one question first.")
    moved = await database.interviews.find_one_and_update(
        {"_id": interview["_id"], "stage": "adding"},
        {
            "$set": {
                "stage": "revising",
                "current": None,
                "proposal": None,
                # Anything saved after this point waits for the next proposal.
                "round_end": len(interview["turns"]),
                "write_status": "writing",
                "write_retried": False,
                "updated_at": datetime.now(UTC),
            }
        },
        return_document=ReturnDocument.AFTER,
    )
    if moved is None:
        return await get_interview(database, interview["user_id"])
    background.add_task(write_proposal, database, claude, moved["_id"])
    return moved


async def restart_writing(
    database: AsyncDatabase, claude: Claude, interview: dict, background: BackgroundTasks
) -> dict:
    """Run a failed background step again. Only one request gets to, however many arrive."""
    moved = await database.interviews.find_one_and_update(
        {"_id": interview["_id"], "stage": interview["stage"], "updated_at": interview["updated_at"]},
        {"$set": {"write_status": "writing", "write_retried": True, "updated_at": datetime.now(UTC)}},
        return_document=ReturnDocument.AFTER,
    )
    if moved is None:
        return await get_interview(database, interview["user_id"])
    background.add_task(WRITERS[interview["stage"]], database, claude, moved["_id"])
    return moved


async def schedule_proposal(
    database: AsyncDatabase, claude: Claude | None, interview_id: str, background: BackgroundTasks
) -> None:
    """Write proposed changes in the background, or, with AI not set up, mark them failed so the
    member's return retries once it is. The decision that led here is saved either way."""
    if claude is None:
        await database.interviews.update_one(
            {"_id": interview_id, "stage": "revising"},
            {"$set": {"write_status": "failed", "write_retried": False, "updated_at": datetime.now(UTC)}},
        )
        return
    background.add_task(write_proposal, database, claude, interview_id)


async def write_proposal(database: AsyncDatabase, claude: Claude, interview_id: str) -> None:
    """Runs in the background, with nobody to send an error to, so every failure lands in `write_status`."""
    interview = await database.interviews.find_one({"_id": interview_id})
    if interview is None or interview["stage"] != "revising" or interview.get("proposal"):
        return
    try:
        book = await books.get_book_of(database, interview["user_id"])
        names = await full_names_of(database, [interview["user_id"]])
        turns = book_turns(interview)[: interview["round_end"]]
        revision = await engine.revise_book(
            claude,
            turns=turns,
            round_start=interview["round_start"],
            chapters=[DraftChapter.model_validate(chapter) for chapter in book["chapters"]],
            blurb=book.get("blurb"),
            off_limits=off_limits_of(interview),
            member_names=list(names.values()),
            spark_titles=spark_titles_of(interview),
            leaks=leak_check(interview),
            clips=librarian.clips_of(interview.get("notebook", [])),
        )
    except Exception:
        logger.exception("Couldn't write the proposed changes for interview %s", interview_id)
        await database.interviews.update_one(
            {"_id": interview_id, "stage": "revising", "proposal": None},
            {"$set": {"write_status": "failed", "updated_at": datetime.now(UTC)}},
        )
        return
    if revision.changes:
        await database.interviews.update_one(
            {"_id": interview_id, "stage": "revising", "proposal": None},
            {
                "$set": {
                    "proposal": revision.model_dump(),
                    "write_status": "ready",
                    "updated_at": datetime.now(UTC),
                }
            },
        )
        return
    # Nothing usable: say so plainly and go back to the book as it was. If only a name stood in the
    # way, the question opens again, so the member can say it without the name.
    if revision.dropped_for_names and interview.get("reading_question_id"):
        await database.reading_questions.update_one(
            {"_id": interview["reading_question_id"]}, {"$set": {"answered_at": None}}
        )
    next_round = await end_revising(
        database,
        interview_id,
        {
            "nothing_new": True,
            "dropped_for_names": revision.dropped_for_names,
            "dropped_words": revision.dropped_words,
        },
    )
    if next_round:
        await write_proposal(database, claude, interview_id)


async def end_revising(database: AsyncDatabase, interview_id: str, fields: dict) -> bool:
    """Leave revising. A reading answer saved meanwhile starts its own proposal; True if one did."""
    interview = await database.interviews.find_one({"_id": interview_id})
    round_end = interview.get("round_end", len(interview["turns"]))
    now = datetime.now(UTC)
    if len(interview["turns"]) > round_end:
        await database.interviews.update_one(
            {"_id": interview_id},
            {
                "$set": {
                    **fields,
                    "proposal": None,
                    "round_start": round_end,
                    "round_end": len(interview["turns"]),
                    "write_status": "writing",
                    "write_retried": False,
                    "updated_at": now,
                }
            },
        )
        return True
    await database.interviews.update_one(
        {"_id": interview_id},
        {"$set": {**fields, "stage": "done", "proposal": None, "current": None, "updated_at": now}},
    )
    return False


def _selected(proposal: dict, approved: list[str]) -> list[dict]:
    chosen = set(approved)
    if chosen - {change["id"] for change in proposal["changes"]}:
        raise HTTPException(status_code=422, detail="That isn't one of the proposed changes.")
    return [change for change in proposal["changes"] if change["id"] in chosen]


def _revision_parts(changes: list[dict]) -> dict:
    return {
        "improved": [_approved_chapter(c, c["chapter_id"]) for c in changes if c["kind"] == "improve"],
        "added": [
            {**_approved_chapter(c, c["id"]), "position": c.get("position")}
            for c in changes
            if c["kind"] == "new"
        ],
        "removed": [c["chapter_id"] for c in changes if c["kind"] == "remove"],
    }


def _shown_blurb(proposal: dict, changes: list[dict]) -> str | None:
    """The back cover the member has already seen for exactly this selection, if there is one."""
    if len(changes) == len(proposal["changes"]) and proposal.get("blurb"):
        return proposal["blurb"]
    selection = proposal.get("selection") or {}
    if selection.get("status") == "ready" and selection["approved"] == sorted(c["id"] for c in changes):
        return selection["blurb"]
    return None


async def revising_proposal(database: AsyncDatabase, user: dict) -> tuple[dict, dict]:
    interview = await get_interview(database, user["_id"])
    proposal = interview.get("proposal")
    if interview["stage"] != "revising" or not proposal:
        raise conflict("There are no proposed changes to review.")
    return interview, proposal


async def save_choices(database: AsyncDatabase, user: dict, approved: list[str]) -> dict:
    """Save the member's choices as they're pressed, so they survive leaving. Nothing is applied."""
    interview, proposal = await revising_proposal(database, user)
    choices = sorted(change["id"] for change in _selected(proposal, approved))
    updated = await database.interviews.find_one_and_update(
        {"_id": interview["_id"], "stage": "revising"},
        {"$set": {"proposal.choices": choices}},
        return_document=ReturnDocument.AFTER,
    )
    return updated or await get_interview(database, user["_id"])


async def start_selection_blurb(
    database: AsyncDatabase, claude: Claude, user: dict, background: BackgroundTasks
) -> dict:
    """Get the back cover for the saved choices, for the member to read before confirming. With some
    declined it's written in the background, because the proposed one may describe a declined chapter."""
    interview, proposal = await revising_proposal(database, user)
    if proposal.get("choices") is None:
        raise conflict("Choose which changes you want first.")
    status, _ = selection_blurb_state(proposal)
    if status in ("writing", "ready"):
        return interview
    changes = _selected(proposal, proposal["choices"])
    book = await books.get_book_of(database, user["_id"])
    selection = {
        "approved": proposal["choices"],
        "blurb": None,
        "status": "writing",
        "started_at": datetime.now(UTC),
    }
    shown = _full_proposal_blurb(proposal, changes) if changes else book.get("blurb")
    if shown or not changes:
        selection |= {"blurb": shown, "status": "ready"}
    updated = await database.interviews.find_one_and_update(
        {"_id": interview["_id"], "stage": "revising"},
        {"$set": {"proposal.selection": selection}},
        return_document=ReturnDocument.AFTER,
    )
    if updated is None:
        return await get_interview(database, user["_id"])
    if selection["status"] == "writing":
        background.add_task(write_selection_blurb, database, claude, interview["_id"], proposal["choices"])
    return updated


def _full_proposal_blurb(proposal: dict, changes: list[dict]) -> str | None:
    return proposal.get("blurb") if len(changes) == len(proposal["changes"]) else None


async def write_selection_blurb(
    database: AsyncDatabase, claude: Claude, interview_id: str, approved: list[str]
) -> None:
    """Runs in the background. If the choices have changed by the time it lands, it's marked stale by
    comparison with them, and never applied."""
    interview = await database.interviews.find_one({"_id": interview_id, "stage": "revising"})
    if interview is None or not interview.get("proposal"):
        return
    this_write = {"_id": interview_id, "stage": "revising", "proposal.selection.approved": approved}
    try:
        book = await books.get_book_of(database, interview["user_id"])
        changes = _selected(interview["proposal"], approved)
        chapters = books.revised_chapters(book["chapters"], **_revision_parts(changes))
        blurb = await engine.write_blurb(
            claude,
            turns=book_turns(interview),
            chapters=[DraftChapter.model_validate(chapter) for chapter in chapters],
            leaks=leak_check(interview),
        )
    except Exception:
        logger.exception("Couldn't write the back cover for interview %s", interview_id)
        await database.interviews.update_one(this_write, {"$set": {"proposal.selection.status": "failed"}})
        return
    await database.interviews.update_one(
        this_write, {"$set": {"proposal.selection.status": "ready", "proposal.selection.blurb": blurb}}
    )


async def changes_waiting(database: AsyncDatabase, user_id: str) -> bool:
    """Contract for books: proposed changes are waiting for this member, so their book can't be edited."""
    return await database.interviews.count_documents({"user_id": user_id, "stage": "revising"}) > 0


async def nothing_open(database: AsyncDatabase, user_id: str) -> bool:
    """Contract for books: no questions or changes are open on this member's book, so it can be undone."""
    interview = await database.interviews.find_one({"user_id": user_id}, {"stage": 1})
    return interview is None or interview["stage"] == "done"


async def apply_revision(
    database: AsyncDatabase,
    claude: Claude,
    user: dict,
    approved: list[str],
    blurb_choice: str,
    background: BackgroundTasks,
) -> MyBookResponse:
    """Apply the approved changes and drop the rest. The book on the shelf changes only here, and
    only with text the member was shown."""
    interview, proposal = await revising_proposal(database, user)
    changes = _selected(proposal, approved)
    book = await books.get_book_of(database, user["_id"])
    if changes:
        blurb = None
        if blurb_choice == "use":
            blurb = _shown_blurb(proposal, changes)
            if blurb is None:
                raise conflict("Read the back cover for this selection first.")
        parts = _revision_parts(changes)
        removed = [c for c in book["chapters"] if c["id"] in parts["removed"]]
        book = await books.apply_revision(database, user["_id"], **parts, blurb=blurb)
        if book is None:
            raise conflict("That can't be applied to your book as it is now. Please look at it again.")
        if removed:
            await remember_removed(database, interview["_id"], removed)
    declined = [
        _remembered(change)
        for change in proposal["changes"]
        if change not in changes and change["kind"] != "remove"
    ]
    if declined:
        await database.interviews.update_one(
            {"_id": interview["_id"]}, {"$push": {"declined_changes": {"$each": declined}}}
        )
    if await end_revising(database, interview["_id"], {}):
        # A reading answer saved meanwhile is being written up, so this can't be undone just yet.
        await schedule_proposal(database, claude, interview["_id"], background)
        return books.my_book_view(book, undoable=False)
    # Nothing applied, so there's nothing of this decision to undo. An older revision isn't offered here.
    return books.my_book_view(book, undoable=bool(changes))


def _approved_chapter(change: dict, chapter_id: str) -> dict:
    return {
        "id": chapter_id,
        "title": change["title"],
        "text": books.chapter_text(change),
        "quotes": change["quotes"],
    }


async def propose_removal(database: AsyncDatabase, user: dict, chapter_id: str) -> dict:
    """Take a chapter out of a book on the shelf. It goes through the same confirm step as any other
    change: nothing happens until POST /interview/revision."""
    interview = await interview_for_book(database, user["_id"])
    book = await books.get_book_of(database, user["_id"])
    if interview["stage"] != "done" or book is None or book["status"] not in books.PUBLISHED:
        raise conflict("Finish what's waiting in your book first.")
    chapter = next((c for c in book["chapters"] if c["id"] == chapter_id), None)
    if chapter is None:
        raise HTTPException(status_code=404, detail="That chapter isn't in your book.")
    if len(book["chapters"]) <= books.MIN_CHAPTERS:
        raise conflict(f"A book needs at least {books.MIN_CHAPTERS} chapters.")
    change = Change(
        id=str(uuid4()),
        kind="remove",
        chapter_id=chapter_id,
        title=chapter["title"],
        text=books.chapter_text(chapter),
        quotes=chapter["quotes"],
        note="Takes this chapter out of your book.",
        current={"title": chapter["title"], "text": books.chapter_text(chapter)},
    )
    updated = await database.interviews.find_one_and_update(
        {"_id": interview["_id"], "stage": "done"},
        {
            "$set": {
                "stage": "revising",
                "proposal": {"changes": [change.model_dump()], "blurb": None},
                "round_start": len(interview["turns"]),
                "round_end": len(interview["turns"]),
                "write_status": "ready",
                "nothing_new": False,
                "dropped_for_names": False,
                "updated_at": datetime.now(UTC),
            }
        },
        return_document=ReturnDocument.AFTER,
    )
    if updated is None:
        raise conflict("Finish what's waiting in your book first.")
    return updated


async def cancel_removal(
    database: AsyncDatabase, claude: Claude, user: dict, background: BackgroundTasks
) -> dict:
    """Back out of a removal the member started: back to `done`, and nothing is recorded as declined."""
    interview, proposal = await revising_proposal(database, user)
    if any(change["kind"] != "remove" for change in proposal["changes"]):
        raise conflict("There's no removal to cancel.")
    if await end_revising(database, interview["_id"], {}):
        await schedule_proposal(database, claude, interview["_id"], background)
    return await get_interview(database, user["_id"])


async def undo_revision(database: AsyncDatabase, user: dict) -> MyBookResponse:
    """Put the book back as it was before the last applied revision."""
    interview = await interview_for_book(database, user["_id"])
    if interview["stage"] != "done":
        raise conflict("Finish what's waiting in your book first.")
    before = await books.get_book_of(database, user["_id"])
    book = await books.undo_revision(database, user["_id"])
    if book is None:
        raise conflict("There's nothing to undo.")
    if (before.get("previous_version") or {}).get("kind") == "edit":
        # The member's own words, taken back: nothing to keep out of later rounds.
        return books.my_book_view(book)
    restored = {chapter["id"]: chapter for chapter in book["chapters"]}
    undone = [
        _remembered(chapter)
        for chapter in before["chapters"]
        if chapter["id"] not in restored or chapter != restored[chapter["id"]]
    ]
    back = [chapter_id for chapter_id in restored if chapter_id not in {c["id"] for c in before["chapters"]}]
    # What they took back isn't asked about again. A removal they took back is no longer off limits.
    await database.interviews.update_one(
        {"_id": interview["_id"]},
        {
            "$push": {"declined_changes": {"$each": undone}},
            "$pull": {"removed_chapters": {"id": {"$in": back}}},
        },
    )
    return books.my_book_view(book)


# The background steps that can be run again after a failure, by the stage they belong to.
WRITERS = {"drafting": write_draft, "finishing": write_book, "revising": write_proposal}


# Sparks (I5). Private to the member who saved them. Nothing here is ever read for anyone else.


def spark_view(spark: dict) -> SparkResponse:
    return SparkResponse.model_validate({**spark, "id": spark["_id"]})


async def spark_cues(database: AsyncDatabase, interview: dict) -> list[dict]:
    """What the Librarian may work from now: only ids and titles, newest first, up to the round's
    limit. Never a chapter's text, its author or the title of its book."""
    room = MAX_SPARKS_PER_ROUND - interview.get("sparks_asked", 0)
    if room <= 0:
        return []
    cursor = database.sparks.find({"user_id": interview["user_id"], "used_at": None}, {"chapter_title": 1})
    newest = await cursor.sort([("created_at", DESCENDING), ("_id", DESCENDING)]).limit(room).to_list()
    return [{"id": spark["_id"], "title": spark["chapter_title"]} for spark in newest]


async def use_spark(database: AsyncDatabase, interview: dict, spark_id: str) -> dict:
    """A spark is used only once a question has actually worked from it. Unused ones stay saved."""
    spark = await database.sparks.find_one_and_update(
        {"_id": spark_id, "user_id": interview["user_id"], "used_at": None},
        {"$set": {"used_at": datetime.now(UTC)}},
    )
    if spark is None:
        return interview
    return await database.interviews.find_one_and_update(
        {"_id": interview["_id"]},
        {"$inc": {"sparks_asked": 1}, "$addToSet": {"asked_spark_titles": spark["chapter_title"]}},
        return_document=ReturnDocument.AFTER,
    )


async def add_spark(database: AsyncDatabase, user: dict, book_id: str, chapter_id: str) -> SparkResponse:
    """Save "I have one like this" on a chapter of someone else's book. Saving it twice is fine."""
    book = await books.get_public_book(database, book_id)
    chapter = next((c for c in book["chapters"] if c["id"] == chapter_id), None) if book else None
    if chapter is None:
        raise HTTPException(status_code=404, detail="That chapter isn't on the shelf.")
    if book["author_id"] == user["_id"]:
        raise conflict("This is your own book.")
    existing = await database.sparks.find_one({"user_id": user["_id"], "chapter_id": chapter_id})
    if existing and existing["used_at"] is None:
        return spark_view(existing)
    unused = await database.sparks.count_documents({"user_id": user["_id"], "used_at": None})
    if unused >= MAX_UNUSED_SPARKS:
        raise conflict("You have plenty saved for your next round. Remove one to add another.")
    now = datetime.now(UTC)
    if existing:
        # Used in an earlier round, and saved again: it goes back in for the next one.
        await database.sparks.update_one(
            {"_id": existing["_id"]}, {"$set": {"used_at": None, "created_at": now}}
        )
        return spark_view({**existing, "used_at": None, "created_at": now})
    spark = {
        "_id": str(uuid4()),
        "user_id": user["_id"],
        "book_id": book_id,
        # Whose book it is, so their account deletion can take this spark with it.
        "book_author_id": book["author_id"],
        "chapter_id": chapter_id,
        "chapter_title": chapter["title"],
        "created_at": now,
        "used_at": None,
    }
    try:
        await database.sparks.insert_one(spark)
    except DuplicateKeyError:
        return spark_view(await database.sparks.find_one({"user_id": user["_id"], "chapter_id": chapter_id}))
    return spark_view(spark)


async def list_sparks(database: AsyncDatabase, user: dict) -> list[SparkResponse]:
    """The member's own sparks waiting for their next round."""
    cursor = database.sparks.find({"user_id": user["_id"], "used_at": None}).sort("created_at", ASCENDING)
    return [spark_view(spark) for spark in await cursor.to_list()]


async def remove_spark(database: AsyncDatabase, user: dict, spark_id: str) -> None:
    result = await database.sparks.delete_one({"_id": spark_id, "user_id": user["_id"]})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="That spark isn't yours, or it's gone.")


# The question after a reading (I6).


async def ask_after_reading(database: AsyncDatabase, author_id: str, checkout_id: str) -> None:
    """Contract for checkouts (C4): call once "Did you meet?" confirms the meeting happened. Safe to
    call again. The reader isn't stored here, so they can't reach a prompt or a book."""
    # Two confirmations at the same moment: the other one made it.
    with contextlib.suppress(DuplicateKeyError):
        await database.reading_questions.update_one(
            {"checkout_id": checkout_id},
            {
                "$setOnInsert": {
                    "_id": str(uuid4()),
                    "author_id": author_id,
                    "created_at": datetime.now(UTC),
                    "answered_at": None,
                    "dismissed_at": None,
                }
            },
            upsert=True,
        )


async def list_reading_questions(database: AsyncDatabase, user: dict) -> list[ReadingQuestionResponse]:
    """The newest question waiting, with who the reading was with. Older ones go away after a while."""
    waiting = {"author_id": user["_id"], "answered_at": None, "dismissed_at": None}
    newest = await database.reading_questions.find_one(
        waiting, sort=[("created_at", DESCENDING), ("_id", DESCENDING)]
    )
    if newest is None:
        return []
    now = datetime.now(UTC)
    await database.reading_questions.update_many(
        {
            **waiting,
            "_id": {"$ne": newest["_id"]},
            "created_at": {"$lt": now - timedelta(days=READING_QUESTION_DAYS)},
        },
        {"$set": {"dismissed_at": now}},
    )
    return [
        ReadingQuestionResponse(
            id=newest["_id"],
            question=READING_QUESTION,
            created_at=newest["created_at"],
            reader_name=await _reader_name(database, user["_id"], newest["checkout_id"]),
        )
    ]


async def _reader_name(database: AsyncDatabase, author_id: str, checkout_id: str) -> str | None:
    checkout = await checkouts.get_checkout_for(database, checkout_id, author_id)
    if checkout is None:
        return None
    return (await full_names_of(database, [checkout["reader_id"]])).get(checkout["reader_id"])


async def claim_reading_question(
    database: AsyncDatabase, user: dict, question_id: str, field: str, *, answer: str | None = None
) -> None:
    """Mark a waiting question answered or dismissed. It can only happen once."""
    changes: dict = {field: datetime.now(UTC)}
    if answer is not None:
        # Kept so a resend can be told apart from another screen answering first.
        changes["answer"] = answer
    claimed = await database.reading_questions.update_one(
        {"_id": question_id, "author_id": user["_id"], "answered_at": None, "dismissed_at": None},
        {"$set": changes},
    )
    if claimed.modified_count == 0:
        raise HTTPException(status_code=404, detail="That question isn't waiting for you.")


async def check_reading_question(
    database: AsyncDatabase, user: dict, question_id: str, text: str, interview: dict
) -> None:
    """Someone else's question or an unknown one is a 404. This member's, already dealt with, is a stale
    send: `already_saved` says whether it was this same answer, or another screen got there first."""
    question = await database.reading_questions.find_one({"_id": question_id, "author_id": user["_id"]})
    if question is None:
        raise HTTPException(status_code=404, detail="That question isn't waiting for you.")
    if question["answered_at"] or question["dismissed_at"]:
        same = bool(question["answered_at"]) and question.get("answer") == text.strip()
        raise StaleQuestion(interview, already_saved=same)


async def dismiss_reading_question(database: AsyncDatabase, user: dict, question_id: str) -> None:
    await claim_reading_question(database, user, question_id, "dismissed_at")


async def answer_reading_question(
    database: AsyncDatabase,
    claude: Claude,
    user: dict,
    question_id: str,
    text: str,
    background: BackgroundTasks,
) -> dict:
    """Save the answer as a turn. From `done` it goes to revise right away. During a round it's
    included when the round finishes. While changes are waiting, it runs after the member decides."""
    interview = await interview_for_book(database, user["_id"])
    if interview["stage"] not in ("done", "adding", "revising"):
        raise conflict("Finish your book first.")
    await check_reading_question(database, user, question_id, text, interview)
    if interview["stage"] == "done" and claude is None:
        # Only this path writes changes now. The others just save the answer.
        raise ai_not_set_up()
    await check_reading_question(database, user, question_id, text, interview)
    try:
        await claim_reading_question(database, user, question_id, "answered_at", answer=text)
    except HTTPException:
        # Another request claimed it between the check and here.
        await check_reading_question(database, user, question_id, text, interview)
        raise
    await database.interviews.update_one(
        {"_id": interview["_id"]}, {"$set": {"reading_question_id": question_id}}
    )
    turn = {"question": READING_QUESTION, "answer": text, "phase": "reading"}
    now = datetime.now(UTC)
    if interview["stage"] == "done":
        count = len(interview["turns"])
        updated = await database.interviews.find_one_and_update(
            {"_id": interview["_id"], "stage": "done"},
            {
                "$push": {"turns": turn},
                "$set": {
                    "stage": "revising",
                    "round_start": count,
                    "round_end": count + 1,
                    "proposal": None,
                    "current": None,
                    "nothing_new": False,
                    "dropped_for_names": False,
                    "write_status": "writing",
                    "write_retried": False,
                    "updated_at": now,
                },
            },
            return_document=ReturnDocument.AFTER,
        )
        if updated is not None:
            await schedule_proposal(database, claude, updated["_id"], background)
            return updated
    # In a round or waiting on a decision. `updated_at` stays, as nothing about the state has moved.
    return await database.interviews.find_one_and_update(
        {"_id": interview["_id"]}, {"$push": {"turns": turn}}, return_document=ReturnDocument.AFTER
    )


@on_account_deleted
async def delete_interview_of(database: AsyncDatabase, user_id: str) -> None:
    """Account deletion: the member's interview, résumé text, sparks and reading questions go, and so
    do other members' unused sparks on this member's book, whose title would otherwise still feed
    their interviews. Safe to run twice."""
    interviews = await database.interviews.find({"user_id": user_id}, {"_id": 1}).to_list()
    await database.resume_texts.delete_many({"_id": {"$in": [interview["_id"] for interview in interviews]}})
    await database.interviews.delete_many({"user_id": user_id})
    await database.sparks.delete_many({"user_id": user_id})
    await database.reading_questions.delete_many({"author_id": user_id})
    book = await books.get_book_of(database, user_id)
    pointing_here = [{"book_author_id": user_id}] + ([{"book_id": book["_id"]}] if book else [])
    await database.sparks.delete_many({"used_at": None, "$or": pointing_here})


# The Librarian's live notes (L1, docs/librarian-plan.md). Marks and notebook entries are kept on the
# interview: a working set on the waiting question, final marks on each turn, and one notebook.


def _turn_number(interview: dict) -> int:
    """The turn number of the answer being written, 1 for the first."""
    return len(interview["turns"]) + 1


def _working(current: dict) -> dict:
    return current.get("librarian") or {"marks": [], "calls": 0, "silent": False, "last_text": ""}


def _silent_turns(interview: dict) -> list[int]:
    return [n for n, turn in enumerate(interview["turns"], start=1) if turn.get("silent")]


def _member_words(interview: dict) -> str:
    silent = set(_silent_turns(interview))
    return " ".join(turn["answer"] for n, turn in enumerate(interview["turns"], start=1) if n not in silent)


def librarian_view(interview: dict) -> LibrarianState:
    current = interview.get("current") or {}
    working = _working(current) if current else {"marks": [], "silent": False}
    return LibrarianState(
        turns=[
            AnsweredTurn(
                question=turn["question"],
                answer=turn["answer"],
                marks=[Mark.model_validate(mark) for mark in turn.get("marks", [])],
                silent=turn.get("silent", False),
            )
            for turn in interview["turns"]
        ],
        current_marks=[Mark.model_validate(mark) for mark in working["marks"]],
        current_silent=working["silent"],
        notebook=[Entry.model_validate(entry) for entry in interview.get("notebook", [])],
    )


def buildable_entries(interview: dict) -> list[dict]:
    """What the next question may build on: open `saving` entries, and `chapter` entries."""
    return [
        {"id": entry["id"], "kind": entry["kind"], "text": entry["text"]}
        for entry in interview.get("notebook", [])
        if (entry["kind"] == "saving" and entry.get("status", "open") == "open") or entry["kind"] == "chapter"
    ]


def _checked_builds_on(entry_id: str | None, notebook: list[dict]) -> str | None:
    """Only an entry the question writer was actually shown counts."""
    return entry_id if entry_id and any(entry["id"] == entry_id for entry in notebook) else None


async def mark_built_on(database: AsyncDatabase, interview: dict, entry_id: str) -> dict:
    """The question is out: circle its source entry, and tick it off if it was a `saving` entry."""
    entry = next((e for e in interview.get("notebook", []) if e["id"] == entry_id), None)
    if entry is None:
        return interview
    # Only that entry is touched, so the final look adding to the notebook at the same time is kept.
    updated = await database.interviews.find_one_and_update(
        {"_id": interview["_id"], "notebook.id": entry_id},
        {"$set": {"notebook.$.status": "ticked" if entry["kind"] == "saving" else "circled"}},
        return_document=ReturnDocument.AFTER,
    )
    return updated or interview


def final_notes(interview: dict, text: str) -> tuple[dict, list[dict]]:
    """The turn as saved on Send or Skip, with the marks that still hold on the final words, and the
    notebook with this answer's entries that no longer hold rubbed out. A silent or skipped answer
    keeps none of either."""
    current = interview["current"]
    number = _turn_number(interview)
    working = _working(current)
    silent = bool(text.strip()) and (working["silent"] or silence.is_silent(text))
    marks = (
        []
        if silent
        else [
            mark.model_dump()
            for mark in librarian.marks_that_hold([Mark.model_validate(m) for m in working["marks"]], text)
        ]
    )
    # A bet this answer settled stays settled only if the words that settled it were sent.
    notebook = _reopen_bets(interview.get("notebook", []), number, "" if silent else text)
    mine = [Entry.model_validate(entry) for entry in notebook if entry.get("turn") == number]
    held = set() if silent or not text.strip() else {e.id for e in librarian.entries_that_hold(mine, text)}
    notebook = [entry for entry in notebook if entry.get("turn") != number or entry["id"] in held]
    turn = {"question": _question_text(current), "answer": text, "phase": current["phase"]}
    # Only what's there is stored, so a turn with no Librarian on it looks as it always did.
    if marks:
        turn["marks"] = marks
    if silent:
        turn["silent"] = True
    return turn, notebook


def _used(interview: dict, current_marks: list[Mark], move: str) -> bool:
    saved = [mark for turn in interview["turns"] for mark in turn.get("marks", [])]
    return any(mark["move"] == move for mark in saved) or any(mark.move == move for mark in current_marks)


def _within_rate(interview: dict, now: datetime) -> tuple[bool, dict]:
    rate = interview.get("notes_rate") or {}
    since = rate.get("since")
    if since is not None and since.tzinfo is None:
        since = since.replace(tzinfo=UTC)
    if since is None or now - since >= timedelta(hours=1):
        rate = {"since": now, "count": 0}
    return rate["count"] < librarian.MAX_CALLS_PER_HOUR, rate


def _reopen_bets(notebook: list[dict], number: int, text: str) -> list[dict]:
    """A bet this answer settled goes back to open if the words that settled it are gone."""
    reopened = []
    for entry in notebook:
        if entry.get("settled_turn") == number and not librarian.occurrences(
            text, entry.get("settled_by", "")
        ):
            entry = {
                **entry,
                "status": "open",
                "outcome_note": None,
                "settled_turn": None,
                "settled_by": None,
            }
        reopened.append(entry)
    return reopened


async def notes(
    database: AsyncDatabase, claude: Claude | None, user: dict, data: NotesRequest
) -> NotesResponse:
    """One look at the answer as it's typed. Model calls are skipped unless a sentence has ended since
    the last look, when the answer has gone silent, past the per-answer and hourly caps, and when AI isn't
    set up; then the marks and entries that still hold are kept and nothing is added. A failed call
    degrades the same way: the Librarian failing to be sharp is never an error for the member."""
    interview = await get_interview(database, user["_id"])
    current = interview.get("current")
    if (
        interview["stage"] not in ASKING_STAGES
        or current is None
        or current.get("question_id") != data.question_id
    ):
        raise conflict("That isn't the question waiting for an answer.")
    number = _turn_number(interview)
    working = _working(current)
    text = data.text
    before = _reopen_bets(interview.get("notebook", []), number, text)
    mine = [Entry.model_validate(entry) for entry in before if entry.get("turn") == number]
    others = [entry for entry in before if entry.get("turn") != number]
    held = [Mark.model_validate(m) for m in working["marks"]]
    marks = librarian.marks_that_hold(held, text)
    lost = [mark for mark in held if mark not in marks]
    entries = librarian.entries_that_hold(mine, text)
    erased = [entry.id for entry in mine if entry not in entries]
    added_marks: list[Mark] = []
    revised_marks: list[Mark] = []
    added_entries: list[Entry] = []
    revised: list[Entry] = []
    conceded = interview.get("conceded", False)
    silent = working["silent"] or silence.is_silent(text)
    calls, now = working["calls"], datetime.now(UTC)
    within, rate = _within_rate(interview, now)
    # The shortcut compares with the text at the last real look, so typing a word at a time adds up.
    looked_at = working["last_text"] or data.previous_text
    may_call = not silent and claude is not None and within and calls < librarian.MAX_CALLS_PER_ANSWER
    if may_call and not librarian.nothing_to_read(looked_at, text):
        context = librarian.Context(
            question=current["question"],
            question_number=number,
            setting="a round of adding to their book" if interview["stage"] == "adding" else "the interview",
            earlier=turns_of(interview),
            silent_turns=_silent_turns(interview),
            answer=text,
            pasted=data.pasted,
            marks=marks,
            entries=entries,
            notebook=[Entry.model_validate(entry) for entry in others],
            lost_marks=lost,
            back_cover_used=_used(interview, marks, "back_cover"),
            running_bit_used=_used(interview, marks, "circle"),
            conceded=conceded,
        )
        calls += 1
        looked_at = text
        rate = {**rate, "count": rate["count"] + 1}
        try:
            looked = await librarian.look(librarian.on_notes_model(claude), context)
        except (ClaudeRefused, BudgetExceeded, anthropic.APIError, ValueError):
            logger.warning("The Librarian's notes call failed for interview %s", interview["_id"])
        else:
            silent = looked.silent
            if not silent:
                marks, added_marks, revised_marks = looked.marks, looked.added_marks, looked.revised_marks
                entries, added_entries = looked.entries, looked.added_entries
                revised = looked.revised_entries
                erased += [entry_id for entry_id in looked.erased_entries if entry_id not in erased]
                conceded = conceded or looked.conceded
                settled = {bet.id: (bet, anchor) for bet, anchor in looked.settled}
                others = [
                    {
                        **entry,
                        **settled[entry["id"]][0].model_dump(),
                        "settled_turn": number,
                        "settled_by": settled[entry["id"]][1],
                    }
                    if entry["id"] in settled
                    else entry
                    for entry in others
                ]
                revised += [bet for bet, _ in looked.settled]
    if silent:
        # Everything this answer put on the page is rubbed out, and it gets nothing more.
        erased = [entry.id for entry in mine]
        marks, entries, added_marks, revised_marks, added_entries, revised = [], [], [], [], [], []
        others = _reopen_bets(others, number, "")
    stamped = [{**entry.model_dump(), "turn": number} for entry in entries]
    saved_working = {
        "marks": [m.model_dump() for m in marks],
        "calls": calls,
        "silent": silent,
        "last_text": looked_at,
    }
    await database.interviews.update_one(
        {"_id": interview["_id"], "current.question_id": data.question_id},
        {
            "$set": {
                "current.librarian": saved_working,
                "notebook": [*others, *stamped],
                "notes_rate": rate,
                "conceded": conceded,
            }
        },
    )
    live_entries = {entry["id"] for entry in [*others, *stamped]}
    live_marks = {mark.id for mark in marks}
    changed_marks = {mark.id for mark in [*added_marks, *revised_marks]}
    changed_entries = {entry.id for entry in [*added_entries, *revised]}
    shown = set(data.shown)
    return NotesResponse(
        silent=silent,
        marks=MarksDelta(
            keep=sorted(live_marks - changed_marks),
            add=added_marks,
            revise=revised_marks,
            erase=sorted(
                {m.id for m in lost} - live_marks | {i for i in shown if i.startswith("m_")} - live_marks
            ),
        ),
        notebook=NotebookDelta(
            keep=sorted(live_entries - changed_entries),
            add=added_entries,
            revise=revised,
            erase=sorted({*erased, *(i for i in shown if i.startswith("n_") and i not in live_entries)}),
        ),
    )


# How long GET /interview/notes/final holds on for the last answer's look before saying "pending".
FINAL_NOTES_WAIT_SECONDS = 8.0
FINAL_NOTES_POLL_SECONDS = 0.25
# A look marked running for longer than this died with its request.
FINAL_LOOK_STALE = timedelta(minutes=1)


def final_look_needed(interview: dict, claude: Claude | None, text: str, turn: dict) -> bool:
    """Whether the sent answer has words the Librarian hasn't read: a paste, or typing too quick for
    the looks while typing. Never for a skip or a silent answer, past the caps, or without AI."""
    if claude is None or not text.strip() or turn.get("silent") or _ends_by_limit(interview):
        return False
    working = _working(interview["current"])
    within, _ = _within_rate(interview, datetime.now(UTC))
    # One look past the per-answer cap: the sent words are the ones that count most.
    if not within or working["calls"] > librarian.MAX_CALLS_PER_ANSWER:
        return False
    return text.strip() != (working["last_text"] or "").strip()


def _ends_by_limit(interview: dict) -> bool:
    """Whether this answer ends the interview or round at its limit, so no notebook comes after it."""
    turns = turns_of(interview)
    if interview["stage"] == "adding":
        new = turns[interview["round_start"] :]
        answered = sum(1 for turn in new if turn.answer.strip()) + 1
        return answered >= engine.MAX_ADDING_ANSWERS or len(new) + 1 >= engine.MAX_ADDING_TURNS
    asked = sum(1 for turn in turns if turn.answer.strip()) + 1
    return asked >= engine.MAX_QUESTIONS or len(turns) + 1 >= engine.MAX_TURNS


async def final_look(database: AsyncDatabase, claude: Claude, before: dict, saved: dict, text: str) -> None:
    """Look once more at the answer as sent, and save what it adds onto that turn and the notebook.
    `before` is the interview as it was with the answer still waiting. Never raises: the next question
    must not fail because the Librarian did."""
    question_id = before["current"].get("question_id")
    try:
        response = await _final_look(database, claude, before, saved, text)
    except Exception:
        logger.warning("The Librarian's final look failed for interview %s", before["_id"])
        response = None
    status = "done" if response is not None else "none"
    await database.interviews.update_one(
        {"_id": before["_id"], "final_look.question_id": question_id},
        {
            "$set": {
                "final_look.status": status,
                "final_look.response": response.model_dump() if response is not None else None,
            }
        },
    )


async def _final_look(
    database: AsyncDatabase, claude: Claude, before: dict, saved: dict, text: str
) -> NotesResponse | None:
    current = before["current"]
    number = _turn_number(before)
    index = number - 1
    working = _working(current)
    turn = saved["turns"][index]
    notebook = saved.get("notebook", [])
    mine = [Entry.model_validate(entry) for entry in notebook if entry.get("turn") == number]
    others = [Entry.model_validate(entry) for entry in notebook if entry.get("turn") != number]
    marks = [Mark.model_validate(mark) for mark in turn.get("marks", [])]
    held = [Mark.model_validate(mark) for mark in working["marks"]]
    lost = [mark for mark in held if mark.id not in {m.id for m in marks}]
    context = librarian.Context(
        question=current["question"],
        question_number=number,
        setting="a round of adding to their book" if before["stage"] == "adding" else "the interview",
        earlier=turns_of(before),
        silent_turns=_silent_turns(before),
        answer=text,
        pasted=False,
        marks=marks,
        entries=mine,
        notebook=others,
        lost_marks=lost,
        back_cover_used=_used(before, marks, "back_cover"),
        running_bit_used=_used(before, marks, "circle"),
        conceded=before.get("conceded", False),
    )
    _, rate = _within_rate(before, datetime.now(UTC))
    await database.interviews.update_one(
        {"_id": before["_id"]}, {"$set": {"notes_rate": {**rate, "count": rate["count"] + 1}}}
    )
    looked = await librarian.look(librarian.on_notes_model(claude), context, quick=True)
    turn_path = f"turns.{index}"
    if looked.silent:
        # As while typing: a silent answer keeps nothing, and the notebook loses what it wrote for it.
        await database.interviews.update_one(
            {"_id": before["_id"]},
            {
                "$set": {f"{turn_path}.silent": True},
                "$unset": {f"{turn_path}.marks": ""},
                "$pull": {"notebook": {"turn": number}},
            },
        )
        return NotesResponse(
            silent=True,
            marks=MarksDelta(keep=[], add=[], revise=[], erase=sorted(m.id for m in marks)),
            notebook=NotebookDelta(keep=[], add=[], revise=[], erase=sorted(e.id for e in mine)),
        )
    erased = [entry_id for entry_id in looked.erased_entries]
    erased += [entry.id for entry in mine if entry.id not in {e.id for e in looked.entries}]
    settled = {bet.id: (bet, anchor) for bet, anchor in looked.settled}
    # Each write touches only its own entries, so the next question circling one can't be undone.
    if erased:
        await database.interviews.update_one(
            {"_id": before["_id"]}, {"$pull": {"notebook": {"id": {"$in": erased}}}}
        )
    for entry in looked.revised_entries:
        extra = {"turn": _entry_turn(notebook, entry.id) or number}
        if entry.id in settled:
            extra |= {"settled_turn": number, "settled_by": settled[entry.id][1]}
        await database.interviews.update_one(
            {"_id": before["_id"], "notebook.id": entry.id},
            {"$set": {"notebook.$": {**entry.model_dump(), **extra}}},
        )
    updates: dict = {"$set": {"conceded": before.get("conceded", False) or looked.conceded}}
    if looked.marks:
        updates["$set"][f"{turn_path}.marks"] = [mark.model_dump() for mark in looked.marks]
    else:
        updates["$unset"] = {f"{turn_path}.marks": ""}
    if looked.added_entries:
        updates["$push"] = {
            "notebook": {"$each": [{**entry.model_dump(), "turn": number} for entry in looked.added_entries]}
        }
    await database.interviews.update_one({"_id": before["_id"]}, updates)
    changed_marks = {mark.id for mark in [*looked.added_marks, *looked.revised_marks]}
    live_marks = {mark.id for mark in looked.marks}
    changed_entries = {entry.id for entry in [*looked.added_entries, *looked.revised_entries]}
    live_entries = {entry.id for entry in [*others, *looked.entries]} - set(erased)
    return NotesResponse(
        silent=False,
        marks=MarksDelta(
            keep=sorted(live_marks - changed_marks),
            add=looked.added_marks,
            revise=looked.revised_marks,
            erase=sorted({m.id for m in [*marks, *lost]} - live_marks),
        ),
        notebook=NotebookDelta(
            keep=sorted(live_entries - changed_entries),
            add=looked.added_entries,
            revise=looked.revised_entries,
            erase=sorted(set(erased)),
        ),
    )


def _entry_turn(notebook: list[dict], entry_id: str) -> int | None:
    return next((entry.get("turn") for entry in notebook if entry["id"] == entry_id), None)


async def final_notes_of(database: AsyncDatabase, user: dict, question_id: str) -> FinalNotesResponse:
    """The final look's notes on the answer to `question_id`, waiting a little for them if they're
    still being written. Asked for alongside the answer, so the answer may not be saved yet either."""
    empty = FinalNotesResponse(
        status="none",
        silent=False,
        marks=MarksDelta(keep=[], add=[], revise=[], erase=[]),
        notebook=NotebookDelta(keep=[], add=[], revise=[], erase=[]),
    )
    loop = asyncio.get_running_loop()
    deadline = loop.time() + FINAL_NOTES_WAIT_SECONDS
    while True:
        interview = await database.interviews.find_one(
            {"user_id": user["_id"]}, {"final_look": 1, "current.question_id": 1}
        )
        if interview is None:
            return empty
        look = interview.get("final_look") or {}
        waiting = (interview.get("current") or {}).get("question_id") == question_id
        if look.get("question_id") == question_id:
            at = look.get("at")
            if at is not None and at.tzinfo is None:
                at = at.replace(tzinfo=UTC)
            if look.get("status") == "done" and look.get("response"):
                return FinalNotesResponse(status="done", **look["response"])
            if look.get("status") != "running" or (at and datetime.now(UTC) - at > FINAL_LOOK_STALE):
                return empty
        elif not waiting:
            # Not this answer's look, and the answer isn't about to be saved either.
            return empty
        if loop.time() >= deadline:
            return empty.model_copy(update={"status": "pending"})
        await asyncio.sleep(FINAL_NOTES_POLL_SECONDS)


async def sign_off_for(
    claude: Claude, interview: dict, title: str, finished: engine.FinishedBook
) -> str | None:
    """The Librarian's handwritten line under the title. A failure leaves it out: the book never
    waits on it, and the member never sees an error for it."""
    try:
        return await librarian.write_sign_off(
            claude,
            title=title,
            blurb=finished.blurb,
            chapter_titles=[chapter.title for chapter in finished.chapters],
            member_text=_member_words(interview),
        )
    except Exception:
        logger.warning("The Librarian's sign-off failed for interview %s", interview["_id"])
        return None
