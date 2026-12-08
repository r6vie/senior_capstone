"""The checkout rules (docs/trove.md §6) and the contract functions other features call."""

import asyncio
import json
import logging
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from anthropic import APIError, transform_schema
from pydantic import BaseModel, ValidationError
from pymongo import DESCENDING, ReturnDocument
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import DuplicateKeyError

from trove.ai.client import Claude, ClaudeRefused, text_of
from trove.ai.prompts import load_prompt
from trove.ai.scripted import ScriptedClaude
from trove.auth.service import first_name_of, full_names_of, on_account_deleted
from trove.books.service import get_public_book
from trove.checkouts.models import MAX_CARD

logger = logging.getLogger(__name__)

OPEN_LIMIT = 3  # open checkouts per reader
ANSWER_DAYS = 7  # an unanswered checkout closes quietly after this
# After a decline, an expiry, the author cancelling after the yes, or a reading, the same reader can check out
# the same book again after this (C1; after a reading, Josef 2026-12-07).
RETRY_DAYS = 30
ASK_DAYS_WITHOUT_TIME = 14  # "Did you meet?" is asked this long after the yes if no time was confirmed
RETURN_DAYS = (
    7  # an unanswered "Did you meet?" returns the copy this long after the meeting (Josef, 2026-12-07)
)
THANKS_DAYS = 7  # after a Past meet, the conversation stays open this long for thanks, then reads only
NOTICE_HOURS = (
    1  # "this checkout was closed" shows on the index for one visit: this long after it's first shown
)

REQUESTED = "requested"
ACCEPTED = "accepted"
DECLINED = "declined"
CANCELLED = "cancelled"
EXPIRED = "expired"
RETURNED = "returned"  # the reading is over: "Did you meet?" was answered, or nobody answered (C4)

# "Did you meet?" answers (docs/trove.md §8). Private: nobody is ever shown another person's answer.
MET = "met"
NOT_YET = "not_yet"
DIDNT = "no"
FINAL_ANSWERS = (MET, DIDNT)

# Why a checkout closed, when it wasn't the usual way. Absent means the status says it all.
ACCOUNT_DELETED = "account_deleted"  # the other person deleted their account (Josef, 2026-12-07)

# A book made for someone who hasn't joined Trove yet can be read but not checked out (Josef, 2026-12-07).
NOT_JOINED = "This book's author hasn't joined Trove yet, so it can't be checked out."
# Shown for every refusal that would otherwise tell the reader about copies, declines or expiries.
UNAVAILABLE = "This book isn't available right now."
NEWEST_FIRST = [("created_at", DESCENDING), ("_id", DESCENDING)]
LIST_LIMIT = 100


class CheckoutRefused(Exception):
    """A rule stops this action. The router turns it into an HTTP error with this status and message."""

    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


async def ensure_indexes(database: AsyncDatabase) -> None:
    # `open` is true while a checkout is requested or accepted. One open checkout per reader and book,
    # even if two arrive at the same moment.
    await database.checkouts.create_index(
        [("reader_id", 1), ("book_id", 1)],
        unique=True,
        partialFilterExpression={"open": True},
        name="checkouts_one_open_per_reader_and_book",
    )
    await database.checkouts.create_index([("reader_id", 1), *NEWEST_FIRST], name="checkouts_reader")
    await database.checkouts.create_index([("author_id", 1), *NEWEST_FIRST], name="checkouts_author")
    await database.checkouts.create_index([("book_id", 1), ("open", 1)], name="checkouts_book_open")
    await database.checkouts.create_index([("status", 1), ("expires_at", 1)], name="checkouts_expiry")
    await database.checkouts.create_index([("status", 1), ("answered_at", 1)], name="checkouts_readings")
    # An author's block on a reader: one per pair (Report a problem, docs/trove.md §6).
    await database.checkout_blocks.create_index(
        [("author_id", 1), ("reader_id", 1)], unique=True, name="checkout_blocks_pair"
    )
    await database.checkout_reports.create_index("checkout_id", name="checkout_reports_checkout")


async def close_expired(database: AsyncDatabase) -> None:
    """Close unanswered checkouts past their time. Run before every read, so nobody needs a background job."""
    await database.checkouts.update_many(
        {"status": REQUESTED, "expires_at": {"$lte": datetime.now(UTC)}},
        # Closed when it expired, not when someone next looked, so the 30-day wait starts on time.
        [
            {
                "$set": {
                    "status": EXPIRED,
                    "open": False,
                    "closed_at": "$expires_at",
                    "updated_at": "$expires_at",
                }
            }
        ],
    )


def as_utc(value: datetime) -> datetime:
    # MongoDB hands back naive datetimes; they are always UTC.
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _key(user_id: str) -> str:
    # Member ids become field names under `answers`. They are UUIDs; refuse anything MongoDB would read
    # as a path or an operator.
    if not user_id or "." in user_id or "$" in user_id:
        raise ValueError("Unexpected member id.")
    return user_id


def _due(checkout: dict, meeting: dict | None) -> datetime:
    # Imported here because meetings imports this module; a top-level import would be circular.
    from trove.meetings.models import SLOT_MINUTES

    if meeting and meeting.get("start"):
        return as_utc(meeting["start"]) + timedelta(minutes=SLOT_MINUTES)
    return as_utc(checkout["answered_at"]) + timedelta(days=ASK_DAYS_WITHOUT_TIME)


async def question_due_at(database: AsyncDatabase, checkout: dict) -> datetime:
    """When "Did you meet?" is asked: once the confirmed meeting is over, or 14 days after the yes."""
    from trove.meetings.service import get_meeting

    return _due(checkout, await get_meeting(database, checkout["_id"]))


async def meetings_of(database: AsyncDatabase, checkouts: list[dict]) -> dict[str, dict]:
    """The meeting of each answered checkout that has one, by checkout id (`start`, `times`, `stretches`), in at most one
    trip."""
    from trove.meetings.service import meetings_by_checkout

    ids = [checkout["_id"] for checkout in checkouts if checkout.get("answered_at")]
    return await meetings_by_checkout(database, ids) if ids else {}


def due_times(checkouts: list[dict], meetings: dict[str, dict]) -> dict[str, datetime]:
    """`question_due_at` for each answered checkout, by id, from meetings already read with `meetings_of`."""
    return {
        checkout["_id"]: _due(checkout, meetings.get(checkout["_id"]))
        for checkout in checkouts
        if checkout.get("answered_at")
    }


async def question_due_times(database: AsyncDatabase, checkouts: list[dict]) -> dict[str, datetime]:
    """`question_due_at` for each accepted or returned checkout, by id, in at most one database trip."""
    return due_times(checkouts, await meetings_of(database, checkouts))


def is_past_meet(checkout: dict) -> bool:
    """Someone said they met and nobody said they didn't (docs/trove.md §8)."""
    answers = [entry["answer"] for entry in (checkout.get("answers") or {}).values()]
    return checkout["status"] == RETURNED and MET in answers and DIDNT not in answers


async def return_overdue(database: AsyncDatabase, scope: dict) -> None:
    """Return the copy of accepted checkouts in `scope` whose "Did you meet?" went unanswered for 14 days.

    Run before reads, like `close_expired`, so nobody needs a background job. Not a Past meet.
    """
    now = datetime.now(UTC)
    # The question is never asked before the yes, so only yeses at least 14 days old can be overdue.
    candidates = await database.checkouts.find(
        {**scope, "status": ACCEPTED, "answered_at": {"$lte": now - timedelta(days=RETURN_DAYS)}}
    ).to_list()
    due = await question_due_times(database, candidates)
    for checkout in candidates:
        returned_at = due[checkout["_id"]] + timedelta(days=RETURN_DAYS)
        if returned_at <= now:
            await database.checkouts.update_one(
                {"_id": checkout["_id"], "status": ACCEPTED},
                {
                    "$set": {
                        "status": RETURNED,
                        "open": False,
                        "met": False,
                        "returned_by": "no_answer",
                        "returned_at": returned_at,
                        "updated_at": now,
                    }
                },
            )


async def _refresh(database: AsyncDatabase, scope: dict) -> None:
    """Bring checkouts in `scope` up to date before reading them: expiries and overdue returns."""
    # Independent (unanswered vs accepted checkouts), so both go to the database at once.
    await asyncio.gather(close_expired(database), return_overdue(database, scope))


async def _open_count(database: AsyncDatabase, field: str, value: str) -> int:
    return await database.checkouts.count_documents({field: value, "open": True})


async def check_out(database: AsyncDatabase, *, reader_id: str, book_id: str, card: str) -> dict:
    """Check out a book with a reader card. Raises CheckoutRefused if a rule stops it.

    A reader needn't have a book of their own (Josef, 2026-12-06), so OPEN_LIMIT is the main brake on spam.
    """
    await _refresh(database, {"$or": [{"reader_id": reader_id}, {"book_id": book_id}]})
    book = await get_public_book(database, book_id)
    if book is None:
        raise CheckoutRefused(404, UNAVAILABLE)
    if book["author_id"] == reader_id:
        raise CheckoutRefused(409, "This is your own book.")
    if book.get("unclaimed"):
        raise CheckoutRefused(409, NOT_JOINED)
    if await database.checkouts.find_one(
        {"reader_id": reader_id, "book_id": book_id, "open": True}, {"_id": 1}
    ):
        raise CheckoutRefused(409, "You've already checked out this book.")

    now = datetime.now(UTC)
    since = now - timedelta(days=RETRY_DAYS)
    turned_away = await database.checkouts.find_one(
        {
            "reader_id": reader_id,
            "book_id": book_id,
            "$or": [
                {"status": {"$in": [DECLINED, EXPIRED]}, "closed_at": {"$gt": since}},
                # The author ending it after the yes counts as a no; the reader ending it doesn't.
                {"status": CANCELLED, "cancelled_by": book["author_id"], "closed_at": {"$gt": since}},
                # A reading, met or not: the same author again after 30 days.
                {"status": RETURNED, "returned_at": {"$gt": since}},
            ],
        },
        {"_id": 1},
    )
    # A blocked reader sees what any turned-away reader sees.
    if turned_away or await is_blocked(database, author_id=book["author_id"], reader_id=reader_id):
        raise CheckoutRefused(409, UNAVAILABLE)
    if await _open_count(database, "reader_id", reader_id) >= OPEN_LIMIT:
        raise CheckoutRefused(409, too_many_message())
    if await _open_count(database, "book_id", book_id) >= book["copies"]:
        raise CheckoutRefused(409, UNAVAILABLE)

    checkout = {
        "_id": str(uuid4()),
        "book_id": book_id,
        "author_id": book["author_id"],
        "reader_id": reader_id,
        # Kept so the checkout still reads well if the book changes or leaves the shelf.
        "book_title": book["title"],
        "author_name": book["author_name"],
        # The reader card. Stored as `message`, its name from before the card, so every checkout reads alike.
        "message": card,
        "status": REQUESTED,
        "open": True,
        "created_at": now,
        "updated_at": now,
        "expires_at": now + timedelta(days=ANSWER_DAYS),
    }
    try:
        await database.checkouts.insert_one(checkout)
    except DuplicateKeyError:
        raise CheckoutRefused(409, "You've already checked out this book.") from None

    # Check the limits again now that it's saved, so two checkouts at the same moment can't both slip
    # past them. If both lose, the reader just tries again.
    over_reader = await _open_count(database, "reader_id", reader_id) > OPEN_LIMIT
    over_copies = await _open_count(database, "book_id", book_id) > book["copies"]
    if over_reader or over_copies:
        await database.checkouts.delete_one({"_id": checkout["_id"]})
        raise CheckoutRefused(409, too_many_message() if over_reader else UNAVAILABLE)
    return checkout


def too_many_message() -> str:
    return (
        f"You can have {OPEN_LIMIT} open checkouts at a time. "
        "Cancel one that hasn't been answered, or wait until one is returned."
    )


async def get_checkout(database: AsyncDatabase, checkout_id: str) -> dict | None:
    """The checkout by id, whoever is asking. Only for the app acting on its own, like messaging's notes;
    anything done for a member goes through `get_checkout_for`."""
    await _refresh(database, {"_id": checkout_id})
    return await database.checkouts.find_one({"_id": checkout_id})


async def get_checkout_for(database: AsyncDatabase, checkout_id: str, user_id: str) -> dict | None:
    """The checkout if this user is its reader or author, else None. For messaging and meetings."""
    await _refresh(database, {"_id": checkout_id})
    return await database.checkouts.find_one(
        {"_id": checkout_id, "$or": [{"reader_id": user_id}, {"author_id": user_id}]}
    )


async def _close_requested(
    database: AsyncDatabase, checkout_id: str, owner: dict, changes: dict
) -> dict | None:
    """Move a still-unanswered checkout on. Raises CheckoutRefused if it's missing or already answered."""
    await close_expired(database)
    now = datetime.now(UTC)
    updated = await database.checkouts.find_one_and_update(
        {"_id": checkout_id, "status": REQUESTED, **owner},
        {"$set": {**changes, "updated_at": now}},
        return_document=ReturnDocument.AFTER,
    )
    if updated is not None:
        return updated
    if await database.checkouts.find_one({"_id": checkout_id, **owner}, {"_id": 1}) is None:
        raise CheckoutRefused(404, "We couldn't find that checkout.")
    raise CheckoutRefused(409, "This checkout has already been answered or closed.")


async def accept(database: AsyncDatabase, checkout_id: str, author_id: str) -> dict:
    # The copy was taken when the reader checked out, so accepting never goes over the author's copies.
    now = datetime.now(UTC)
    return await _close_requested(
        database,
        checkout_id,
        {"author_id": author_id},
        {"status": ACCEPTED, "answered_at": now, "expires_at": None},
    )


async def decline(database: AsyncDatabase, checkout_id: str, author_id: str) -> dict:
    now = datetime.now(UTC)
    return await _close_requested(
        database,
        checkout_id,
        {"author_id": author_id},
        {"status": DECLINED, "open": False, "answered_at": now, "closed_at": now, "expires_at": None},
    )


async def cancel(database: AsyncDatabase, checkout_id: str, reader_id: str) -> dict:
    """The reader withdraws an unanswered checkout. Unlike a decline, they can check it out again right away."""
    now = datetime.now(UTC)
    return await _close_requested(
        database,
        checkout_id,
        {"reader_id": reader_id},
        {"status": CANCELLED, "open": False, "closed_at": now, "expires_at": None, "cancelled_by": reader_id},
    )


async def cancel_any(database: AsyncDatabase, checkout_id: str, user_id: str) -> dict:
    """Cancel this checkout for one of its two people: before the yes only the reader can (`cancel`); after
    it, either can, which ends the checkout and returns the copy (Josef, 2026-12-07)."""
    checkout = await get_checkout_for(database, checkout_id, user_id)
    if checkout is None or checkout.get("closed_reason") == ACCOUNT_DELETED:
        raise CheckoutRefused(404, "We couldn't find that checkout.")
    if checkout["status"] == REQUESTED:
        if checkout["reader_id"] != user_id:
            raise CheckoutRefused(409, "Decline it instead.")
        return await cancel(database, checkout_id, user_id)
    now = datetime.now(UTC)
    updated = await database.checkouts.find_one_and_update(
        {"_id": checkout_id, "status": ACCEPTED},
        {
            "$set": {
                "status": CANCELLED,
                "open": False,
                "closed_at": now,
                "cancelled_by": user_id,
                "updated_at": now,
            }
        },
        return_document=ReturnDocument.AFTER,
    )
    if updated is None:
        raise CheckoutRefused(409, "This checkout has already ended.")
    return updated


def is_closed_after_yes(checkout: dict) -> bool:
    """Cancelled by either person after the author said yes."""
    return checkout["status"] == CANCELLED and bool(checkout.get("answered_at"))


# The conversation's rules, all here so they're easy to change (docs/trove.md §6):
#   - it starts with the checkout: the reader's note is its first message (Josef, 2026-12-07, board CheckoutStart);
#   - before the yes only the reader writes, and the author reads it with the request;
#   - from the yes both write; after a Past meet, for THANKS_DAYS more; after any other ending it reads only;
#   - a checkout closed by an account deletion has none (the departed member's messages went with them).


def thread_kept(checkout: dict) -> bool:
    """Whether this checkout has a conversation to read. For messaging."""
    return checkout.get("closed_reason") != ACCOUNT_DELETED


def conversation_open_until(checkout: dict) -> datetime | None:
    """Until when the two can still write, for a Past meet's week of thanks; None when there's no end date.

    Open while accepted; after a Past meet, for THANKS_DAYS more; otherwise read-only. For messaging.
    """
    if checkout["status"] == RETURNED and is_past_meet(checkout) and checkout.get("returned_at"):
        return as_utc(checkout["returned_at"]) + timedelta(days=THANKS_DAYS)
    return None


def conversation_open(checkout: dict, user_id: str | None = None, now: datetime | None = None) -> bool:
    """Whether `user_id` can write in it now; with no user, whether anyone can (for the app's notes, which
    are only posted from the yes on)."""
    if checkout["status"] == REQUESTED:
        return user_id is not None and user_id == checkout["reader_id"]
    if checkout["status"] == ACCEPTED:
        return True
    until = conversation_open_until(checkout)
    return until is not None and (now or datetime.now(UTC)) < until


async def is_blocked(database: AsyncDatabase, *, author_id: str, reader_id: str) -> bool:
    return (
        await database.checkout_blocks.find_one({"author_id": author_id, "reader_id": reader_id}) is not None
    )


async def report(
    database: AsyncDatabase,
    checkout: dict,
    user_id: str,
    *,
    reason: str,
    details: str | None,
    block: bool,
) -> dict:
    """Store a report for the Trove team (nobody else ever sees it), and the author's block if asked for.

    What the team does with a report isn't designed yet (docs/design/decisions.md, 12-07); for now it's kept.
    """
    if block and checkout["author_id"] != user_id:
        raise CheckoutRefused(422, "Only the author can stop a reader from checking out their book.")
    now = datetime.now(UTC)
    role = "author" if checkout["author_id"] == user_id else "reader"
    other = checkout["reader_id"] if role == "author" else checkout["author_id"]
    saved = {
        "_id": str(uuid4()),
        "checkout_id": checkout["_id"],
        "reporter_id": user_id,
        "reporter_role": role,
        "other_id": other,
        "book_id": checkout["book_id"],
        "status_then": checkout["status"],
        "reason": reason,
        "details": details,
        "blocked": block,
        "created_at": now,
    }
    await database.checkout_reports.insert_one(saved)
    if block and other:
        await database.checkout_blocks.update_one(
            {"author_id": user_id, "reader_id": other},
            {"$setOnInsert": {"_id": str(uuid4()), "checkout_id": checkout["_id"], "created_at": now}},
            upsert=True,
        )
    return saved


async def hide(database: AsyncDatabase, checkout_id: str, user_id: str) -> None:
    """Take a closed checkout or a Past meet off this member's own index. The other person still sees theirs."""
    checkout = await get_checkout_for(database, checkout_id, user_id)
    if checkout is None:
        raise CheckoutRefused(404, "We couldn't find that checkout.")
    if checkout.get("open"):
        raise CheckoutRefused(409, "Only a closed checkout can be removed.")
    if checkout.get("closed_reason") == ACCOUNT_DELETED:
        # Nothing of it is worth keeping once the member has seen the line.
        await database.checkouts.delete_one({"_id": checkout_id})
        return
    await database.checkouts.update_one({"_id": checkout_id}, {"$addToSet": {"hidden_by": user_id}})


async def closed_notices(database: AsyncDatabase, user_id: str) -> list[dict]:
    """Checkouts closed because the other person deleted their account, for the index's one line each.

    Shown once: from the first time they're served, for NOTICE_HOURS (so a reload or a second fetch right
    after still has them), then dropped for good.
    """
    now = datetime.now(UTC)
    mine = {
        "closed_reason": ACCOUNT_DELETED,
        "$or": [{"reader_id": user_id}, {"author_id": user_id}],
    }
    await database.checkouts.delete_many(
        {**mine, "notice_seen_at": {"$lte": now - timedelta(hours=NOTICE_HOURS)}}
    )
    await database.checkouts.update_many({**mine, "notice_seen_at": None}, {"$set": {"notice_seen_at": now}})
    return await database.checkouts.find(mine).sort(NEWEST_FIRST).limit(LIST_LIMIT).to_list()


async def checkouts_of_reader(database: AsyncDatabase, reader_id: str) -> list[dict]:
    """Every checkout this member made, newest first."""
    await _refresh(database, {"reader_id": reader_id})
    cursor = database.checkouts.find({"reader_id": reader_id}).sort(NEWEST_FIRST).limit(LIST_LIMIT)
    return await cursor.to_list()


async def open_checkouts_of_author(database: AsyncDatabase, author_id: str) -> list[dict]:
    """Open checkouts of this member's book, newest first."""
    await _refresh(database, {"author_id": author_id})
    cursor = database.checkouts.find({"author_id": author_id, "open": True}).sort(NEWEST_FIRST)
    return await cursor.limit(LIST_LIMIT).to_list()


async def checkouts_page_of(database: AsyncDatabase, user_id: str) -> tuple[list[dict], list[dict]]:
    """The Checkouts page's two lists, after one refresh, read at once. Leaves out what this member removed
    and checkouts closed by an account deletion (those are `closed_notices`).

    Reading: every checkout this member made. Lending: open checkouts of their book, and ones that ended
    after the yes (cancelled, or a reading that wasn't a Past meet), shown closed until removed.
    """
    await _refresh(database, {"$or": [{"reader_id": user_id}, {"author_id": user_id}]})
    shown = {"hidden_by": {"$ne": user_id}, "closed_reason": {"$ne": ACCOUNT_DELETED}}
    reading = database.checkouts.find({"reader_id": user_id, **shown}).sort(NEWEST_FIRST).limit(LIST_LIMIT)
    lending = (
        database.checkouts.find(
            {
                "author_id": user_id,
                **shown,
                "$or": [
                    {"open": True},
                    {"status": CANCELLED, "answered_at": {"$ne": None}},
                    {"status": RETURNED, "met": {"$ne": True}},
                ],
            }
        )
        .sort(NEWEST_FIRST)
        .limit(LIST_LIMIT)
    )
    reading_list, lending_list = await asyncio.gather(reading.to_list(), lending.to_list())
    return reading_list, lending_list


async def fully_checked_out(database: AsyncDatabase, books: list[dict]) -> set[str]:
    """The ids of the books whose copies are all out. Each book needs its `_id` and `copies`.

    For the shelf: a book with no copies left quietly leaves it (docs/trove.md §6). Never show the
    result to a reader as a label or a count.
    """
    await _refresh(database, {"book_id": {"$in": [book["_id"] for book in books]}})
    counts = {
        row["_id"]: row["open"]
        async for row in await database.checkouts.aggregate(
            [
                {"$match": {"book_id": {"$in": [book["_id"] for book in books]}, "open": True}},
                {"$group": {"_id": "$book_id", "open": {"$sum": 1}}},
            ]
        )
    }
    return {book["_id"] for book in books if counts.get(book["_id"], 0) >= book["copies"]}


async def answer_did_you_meet(database: AsyncDatabase, checkout_id: str, user_id: str, answer: str) -> dict:
    """Record this member's private answer to "Did you meet?" (docs/trove.md §8).

    The first "met" or "no" from either person returns the copy. "Not yet" keeps the checkout open to
    reschedule. After the return, the other person can still give their own final answer once.
    Raises CheckoutRefused if it can't be answered (yet). Returns the updated checkout.
    """
    checkout = await get_checkout_for(database, checkout_id, user_id)
    if checkout is None or checkout["status"] not in (ACCEPTED, RETURNED):
        raise CheckoutRefused(404, "We couldn't find that checkout.")
    now = datetime.now(UTC)
    if checkout["status"] == ACCEPTED and now < await question_due_at(database, checkout):
        raise CheckoutRefused(409, "You can answer once the meeting time has passed.")
    key = f"answers.{_key(user_id)}"
    entry = {"answer": answer, "at": now}

    if checkout["status"] == ACCEPTED:
        changes: dict = {key: entry, "updated_at": now}
        if answer in FINAL_ANSWERS:
            changes |= {"status": RETURNED, "open": False, "returned_by": "answer", "returned_at": now}
        # Only while still accepted, so two first answers at the same moment can't both return it.
        updated = await database.checkouts.find_one_and_update(
            {"_id": checkout_id, "status": ACCEPTED},
            {"$set": changes},
            return_document=ReturnDocument.AFTER,
        )
        if updated is None:  # the other person's answer returned it a moment ago
            return await answer_did_you_meet(database, checkout_id, user_id, answer)
    else:
        if answer == NOT_YET:
            raise CheckoutRefused(409, "This reading is over, so there's nothing to reschedule.")
        # One final answer each after the return; "not yet" from before can still become final.
        updated = await database.checkouts.find_one_and_update(
            {"_id": checkout_id, "status": RETURNED, f"{key}.answer": {"$nin": list(FINAL_ANSWERS)}},
            {"$set": {key: entry, "updated_at": now}},
            return_document=ReturnDocument.AFTER,
        )
        if updated is None:
            raise CheckoutRefused(409, "You've already answered.")

    if updated["status"] == RETURNED:
        await recompute_met(database, checkout_id)
        updated = await database.checkouts.find_one({"_id": checkout_id}) or updated
    return updated


async def recompute_met(database: AsyncDatabase, checkout_id: str) -> None:
    """Set `met` (a Past meet, kept so Past meets are one query) from the answers stored right now.

    Worked out by the database in one update, so when both people answer at the same moment the flag
    always matches the answers, whichever lands last: a "met" and no "no" (`is_past_meet`).
    """
    answers = {
        "$map": {
            "input": {"$objectToArray": {"$ifNull": ["$answers", {}]}},
            "as": "entry",
            "in": "$$entry.v.answer",
        }
    }
    await database.checkouts.update_one(
        {"_id": checkout_id, "status": RETURNED},
        [
            {
                "$set": {
                    "met": {
                        "$let": {
                            "vars": {"given": answers},
                            "in": {
                                "$and": [{"$in": [MET, "$$given"]}, {"$not": [{"$in": [DIDNT, "$$given"]}]}]
                            },
                        }
                    }
                }
            }
        ],
    )


def turn_of(
    checkout: dict, user_id: str, *, due: datetime | None, meeting: dict | None, now: datetime
) -> tuple[str | None, str, datetime | None]:
    """Whose move it is on this checkout, for this member: (turn, step, step_at), as in checkouts.models.Step.

    Private: it only ever describes this member's own checkouts. `due` is when "Did you meet?" is asked and
    `meeting` the checkout's meeting (from `meetings_of`).
    """
    from trove.meetings.service import offered_ahead

    status = checkout["status"]
    author = checkout["author_id"] == user_id
    if status == REQUESTED:
        if author:
            return "yours", "answer", as_utc(checkout["expires_at"]) if checkout.get("expires_at") else None
        return "theirs", "asked", as_utc(checkout["created_at"])
    if status != ACCEPTED:
        return None, ("past_meet" if is_past_meet(checkout) else "closed"), None
    start = as_utc(meeting["start"]) if meeting and meeting.get("start") else None
    asked = due is not None and now >= due
    if asked and my_answer(checkout, user_id) != NOT_YET:
        return "yours", "did_you_meet", due + timedelta(days=RETURN_DAYS)
    if start and not asked:
        return None, "scheduled", start
    # Choosing a time (again, after "Not yet").
    other = checkout["reader_id"] if author else checkout["author_id"]
    if offered_ahead(meeting, other, now):
        return "yours", "pick_time", None
    if offered_ahead(meeting, user_id, now):
        return "theirs", "shared_times", None
    return ("yours", "share_times", None) if author else ("theirs", "waiting_for_times", None)


def my_answer(checkout: dict, user_id: str) -> str | None:
    """This member's own answer to "Did you meet?", if any. Never show it to the other person."""
    return ((checkout.get("answers") or {}).get(user_id) or {}).get("answer")


async def past_meet_checkouts(
    database: AsyncDatabase, user_id: str, *, include_hidden: bool = False
) -> list[dict]:
    """The returned checkouts that are Past meets for this member, as reader or author, newest first.

    Ones this member removed from their list are left out unless `include_hidden` (removing hides it from
    your own list only; it's still a Past meet).
    """
    mine = {"$or": [{"reader_id": user_id}, {"author_id": user_id}]}
    await _refresh(database, mine)
    hidden = {} if include_hidden else {"hidden_by": {"$ne": user_id}}
    cursor = database.checkouts.find({**mine, **hidden, "status": RETURNED, "met": True}).sort(
        [("returned_at", DESCENDING), ("_id", DESCENDING)]
    )
    return await cursor.limit(LIST_LIMIT).to_list()


async def past_meets(database: AsyncDatabase, user_id: str) -> list[dict]:
    """Contract (docs/plan.md): the people this member has met, newest first.

    Each is `{"checkout_id", "other_id", "other_name", "book_id"}`, where `book_id` is the book that was
    checked out. For discovery (D4: recommend a book to someone you've met).
    """
    checkouts = await past_meet_checkouts(database, user_id, include_hidden=True)
    others = [c["author_id"] if c["reader_id"] == user_id else c["reader_id"] for c in checkouts]
    names = await full_names_of(database, list(set(others)))
    return [
        {
            "checkout_id": checkout["_id"],
            "other_id": other,
            "other_name": names.get(other, ""),
            "book_id": checkout["book_id"],
        }
        for checkout, other in zip(checkouts, others, strict=True)
    ]


@on_account_deleted
async def remove_checkouts_of(database: AsyncDatabase, user_id: str) -> None:
    """When a member deletes their account, their checkouts go, both ways, and the copies they held return.

    An open checkout closes instead, for the other person: one line on their index says so, once
    (`closed_notices`). What's left of it is only what that line needs: their own id, the book's id and
    title. The departed member's id, name and card go. Their blocks and reports go too.
    """
    now = datetime.now(UTC)
    for role, other_role in (("reader_id", "author_id"), ("author_id", "reader_id")):
        await database.checkouts.update_many(
            {role: user_id, "open": True, other_role: {"$ne": None}},
            {
                "$set": {
                    "status": CANCELLED,
                    "open": False,
                    "closed_reason": ACCOUNT_DELETED,
                    "closed_at": now,
                    "updated_at": now,
                    "expires_at": None,
                    role: None,
                    "message": "",
                    "author_name": "",
                    "answers": {},
                    "notice_seen_at": None,
                }
            },
        )
    await database.checkouts.delete_many({"$or": [{"reader_id": user_id}, {"author_id": user_id}]})
    await database.checkout_blocks.delete_many({"$or": [{"reader_id": user_id}, {"author_id": user_id}]})
    await database.checkout_reports.delete_many({"$or": [{"reporter_id": user_id}, {"other_id": user_id}]})


async def still_accepted(database: AsyncDatabase, checkout_ids: list[str]) -> set[str]:
    """Which of these checkouts are still accepted. For meetings: a confirmed time only counts while its
    checkout is on."""
    await _refresh(database, {"_id": {"$in": checkout_ids}})
    found = database.checkouts.find({"_id": {"$in": checkout_ids}, "status": ACCEPTED}, {"_id": 1})
    return {checkout["_id"] async for checkout in found}


# "Help me write it" (docs/design/system.md, "Open browsing"): one question, then a draft of the card from the
# reader's answer alone.
CARD_QUESTION = "What are you studying, and what made you pick {first_name}'s book?"
CARD_DRAFT_TIMEOUT_SECONDS = 30
# Room for adaptive thinking before the reply: at 600 tokens the thinking could use it all and cut the JSON off.
CARD_MAX_TOKENS = 4000
# A short card the reader is waiting for.
CARD_EFFORT = "low"


def card_of(checkout: dict) -> str:
    """The reader card sent with a checkout (stored as `message`, its name from before the card)."""
    return checkout["message"]


async def card_book(database: AsyncDatabase, book_id: str, reader_id: str) -> tuple[dict, str]:
    """The book a card is being written for, and its author's first name. Raises CheckoutRefused if the
    reader couldn't check it out anyway."""
    book = await get_public_book(database, book_id)
    if book is None:
        raise CheckoutRefused(404, UNAVAILABLE)
    if book["author_id"] == reader_id:
        raise CheckoutRefused(409, "This is your own book.")
    if book.get("unclaimed"):
        raise CheckoutRefused(409, NOT_JOINED)
    # Sample books have no account behind them; their stored name still gives a first name.
    first_name = await first_name_of(database, book["author_id"]) or book["author_name"].split(" ")[0]
    return book, first_name


class CardNotWritten(Exception):
    """The Librarian couldn't draft a card from this answer. `empty` means the answer gave nothing to use."""

    def __init__(self, empty: bool = False):
        super().__init__("empty" if empty else "failed")
        self.empty = empty


async def draft_card(
    claude: Claude | ScriptedClaude, *, book: dict, first_name: str, answer: str, seed: str | None = None
) -> str:
    """Draft a reader card only from the reader's own words: their answer, and the search that led them here
    if there was one. Raises CardNotWritten."""
    payload = {
        "author_first_name": first_name,
        "book_title": book["title"],
        "question": CARD_QUESTION.format(first_name=first_name),
        "answer": answer,
    }
    if seed:
        payload["search"] = seed
    try:
        async with asyncio.timeout(CARD_DRAFT_TIMEOUT_SECONDS):
            response = await claude.create(
                system=load_prompt("checkouts/card"),
                max_tokens=CARD_MAX_TOKENS,
                thinking={"type": "adaptive"},
                output_config={
                    "effort": CARD_EFFORT,
                    "format": {"type": "json_schema", "schema": transform_schema(_CardReply)},
                },
                messages=[{"role": "user", "content": json.dumps(payload, ensure_ascii=False)}],
            )
        card = _CardReply.model_validate_json(_json_object(text_of(response))).card.strip()
    except (APIError, ClaudeRefused, TimeoutError, ValidationError, ValueError) as error:
        logger.warning("Card draft failed: %s", type(error).__name__)
        raise CardNotWritten() from None
    if not card:
        raise CardNotWritten(empty=True)
    if len(card) > MAX_CARD:
        logger.warning("Card draft failed: too long")
        raise CardNotWritten()
    return card


class _CardReply(BaseModel):
    card: str


# The Librarian's start for a checkout note (board CheckoutStart, Josef 2026-12-07): drawn only from the reader's
# own book, when it's on the shelf, and the author's chapters.
START_TIMEOUT_SECONDS = 30
MAX_START = 600
# Room for adaptive thinking before the reply: at 600 tokens the thinking used the budget and cut the JSON off.
START_MAX_TOKENS = 4000
# A short note the reader is waiting for.
START_EFFORT = "low"


class _StartReply(BaseModel):
    note: str
    chapter_id: str | None = None


def _chapters(book: dict) -> list[dict]:
    # Titles and text only: never the grounding quotes or anything else stored with a chapter.
    return [
        {"id": chapter["id"], "title": chapter["title"], "text": chapter["text"]}
        for chapter in book.get("chapters", [])
    ]


async def write_start(
    claude: Claude | ScriptedClaude,
    *,
    book: dict,
    first_name: str,
    reader_book: dict | None,
    avoid: list[str],
) -> tuple[str, str | None]:
    """A start for the checkout note, and the title of the author's chapter it draws on. Raises CardNotWritten."""
    chapters = _chapters(book)
    payload: dict = {
        "author_first_name": first_name,
        "book_title": book["title"],
        "author_chapters": chapters,
    }
    if reader_book:
        payload["reader_book"] = {
            "title": reader_book["title"],
            "chapters": [{"title": c["title"], "text": c["text"]} for c in _chapters(reader_book)],
        }
    if avoid:
        payload["avoid"] = avoid
    try:
        async with asyncio.timeout(START_TIMEOUT_SECONDS):
            response = await claude.create(
                system=load_prompt("checkouts/start"),
                max_tokens=START_MAX_TOKENS,
                thinking={"type": "adaptive"},
                output_config={
                    "effort": START_EFFORT,
                    "format": {"type": "json_schema", "schema": transform_schema(_StartReply)},
                },
                messages=[{"role": "user", "content": json.dumps(payload, ensure_ascii=False)}],
            )
        reply = _StartReply.model_validate_json(_json_object(text_of(response)))
    except (APIError, ClaudeRefused, TimeoutError, ValidationError, ValueError) as error:
        logger.warning("Start note failed: %s", type(error).__name__)
        raise CardNotWritten() from None
    note = reply.note.strip()
    if not note:
        raise CardNotWritten(empty=True)
    if len(note) > MAX_START:
        logger.warning("Start note failed: too long")
        raise CardNotWritten()
    # Only a chapter that's really in the book is named; an unknown id names none.
    title = next((c["title"] for c in chapters if c["id"] == reply.chapter_id), None)
    return note, title


def _json_object(text: str) -> str:
    # The reply is one JSON object, sometimes inside a code fence.
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("No JSON object in the reply.")
    return text[start : end + 1]
