"""The message rules (docs/trove.md §6) and the contract functions other features call.

`messages` holds what people wrote and the app's notes, one document each. `message_threads` holds one
document per checkout (its `_id` is the checkout id) with what the thread needs to remember: who is
on it, when each person last read it, the latest message each person hasn't written themselves, and
when each was last emailed.
"""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from pymongo import ASCENDING, DESCENDING, ReturnDocument
from pymongo.asynchronous.database import AsyncDatabase

from trove.auth.service import full_names_of, on_account_deleted
from trove.checkouts.service import (
    REQUESTED,
    conversation_open,
    conversation_open_until,
    get_checkout,
    get_checkout_for,
    thread_kept,
)
from trove.notifications.service import notify_new_message

RATE_LIMIT = 30  # messages per person per thread...
RATE_WINDOW = timedelta(hours=1)  # ...in this long
EMAIL_GAP = timedelta(minutes=10)  # at most one new-message email per thread per person in this long
MAX_NOTE = 300
THREAD_LIMIT = 500  # messages returned for one thread; threads are short in practice

# Who can read and write a thread, and when, are checkouts' rules (`thread_kept`, `conversation_open`), because
# they follow the checkout's life (docs/trove.md §6, §8).


class MessageRefused(Exception):
    def __init__(self, status_code: int, detail: str, *, retry_after: int | None = None):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail
        self.retry_after = retry_after  # seconds, for a 429


# Missing, someone else's, or not accepted yet all look the same, so nothing leaks about a checkout.
NOT_FOUND = MessageRefused(404, "We couldn't find that conversation.")


async def ensure_indexes(database: AsyncDatabase) -> None:
    await database.messages.create_index(
        [("checkout_id", ASCENDING), ("sent_at", ASCENDING), ("_id", ASCENDING)], name="messages_thread"
    )
    await database.messages.create_index("participants", name="messages_participants")
    await database.message_threads.create_index("participants", name="threads_participants")


def _key(user_id: str) -> str:
    # Member ids become field names in `message_threads`. They are UUIDs; refuse anything MongoDB would
    # read as a path or an operator, so a bad id can never touch another field.
    if not user_id or "." in user_id or "$" in user_id:
        raise ValueError("Unexpected member id.")
    return user_id


def as_utc(value: datetime) -> datetime:
    # MongoDB hands back naive datetimes; they are always UTC.
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def other_person(checkout: dict, user_id: str) -> str:
    return checkout["author_id"] if user_id == checkout["reader_id"] else checkout["reader_id"]


async def readable_checkout(database: AsyncDatabase, checkout_id: str, user_id: str) -> dict:
    """The checkout, if this member is on it and its thread is open or kept as history. Else 404."""
    checkout = await get_checkout_for(database, checkout_id, user_id)
    if checkout is None or not thread_kept(checkout):
        raise NOT_FOUND
    return checkout


def can_write(checkout: dict, user_id: str | None = None) -> bool:
    return conversation_open(checkout, user_id)


def open_until(checkout: dict) -> datetime | None:
    """When writing stops, if it's on a clock (a Past meet's week of thanks)."""
    until = conversation_open_until(checkout)
    return until if until and can_write(checkout) else None


async def messages_of(database: AsyncDatabase, checkout_id: str) -> list[dict]:
    """The thread's latest messages and notes (up to THREAD_LIMIT), oldest first.

    The checkout note isn't stored here. Fetched newest first, so a very long thread drops its oldest
    messages rather than its newest.
    """
    cursor = database.messages.find({"checkout_id": checkout_id}).sort(
        [("sent_at", DESCENDING), ("_id", DESCENDING)]
    )
    return list(reversed(await cursor.limit(THREAD_LIMIT).to_list()))


def event(kind: str, by: str, at: datetime | None = None) -> dict:
    """What an app note records, so each person's screen can word it for them and in their own time zone
    ("You confirmed Thursday at 4:00 PM"): the kind of step (messaging.models.NoteEventKind), who took it,
    and the time it's about."""
    return {"kind": kind, "by": by, "at": at}


async def _add(
    database: AsyncDatabase, checkout: dict, *, sender_id: str | None, text: str, event: dict | None = None
) -> dict:
    """Store a message (or, with no sender, an app note) and mark it new for whoever didn't write it."""
    now = datetime.now(UTC)
    participants = [checkout["reader_id"], checkout["author_id"]]
    message = {
        "_id": str(uuid4()),
        "checkout_id": checkout["_id"],
        "participants": participants,
        "sender_id": sender_id,
        "text": text,
        "sent_at": now,
    }
    if event:
        message["event"] = event
    await database.messages.insert_one(message)
    await database.message_threads.update_one(
        {"_id": checkout["_id"]},
        {
            "$set": {f"incoming.{_key(person)}": now for person in participants if person != sender_id},
            "$setOnInsert": {"participants": participants},
        },
        upsert=True,
    )
    return message


async def send(database: AsyncDatabase, checkout: dict, sender_id: str, text: str) -> dict:
    """One of the two people writes in the thread. Raises MessageRefused if a rule stops it."""
    if not can_write(checkout, sender_id):
        if checkout["status"] == REQUESTED:
            raise MessageRefused(409, "You can write once you've said yes.")
        raise MessageRefused(409, "This conversation is closed. You can still read it.")
    now = datetime.now(UTC)
    # Counted, not reserved: two messages at the very same moment could both pass at 29. That's fine
    # for a limit that only stops spam, and keeps sending to one insert.
    recent = database.messages.find(
        {"checkout_id": checkout["_id"], "sender_id": sender_id, "sent_at": {"$gt": now - RATE_WINDOW}},
        {"sent_at": 1},
    ).sort("sent_at", ASCENDING)
    sent = await recent.to_list(RATE_LIMIT)
    if len(sent) >= RATE_LIMIT:
        retry_after = as_utc(sent[0]["sent_at"]) + RATE_WINDOW - now
        raise MessageRefused(
            429,
            "You've sent a lot of messages in the last hour. Please wait a little.",
            retry_after=max(1, int(retry_after.total_seconds()) + 1),
        )
    # Writing doesn't mark anything read: a message the other person sent a moment ago may not be on
    # your screen yet. The page marks what it has shown (`mark_read`).
    return await _add(database, checkout, sender_id=sender_id, text=text)


async def post_note(
    database: AsyncDatabase, checkout_id: str, text: str, event: dict | None = None
) -> dict | None:
    """Post a short app note into an accepted checkout's thread, such as a confirmed meeting time.

    For other features (docs/plan.md, "Contracts"). Notes show differently from people's messages and
    count as new for both people. Returns the note, or None (posting nothing) if the thread isn't open.
    To email both people about it, pass the note to `email_new_message` as a background task.

    `event` (made with `event`) lets each person's screen word the note for them. `text` is the plain
    fallback, and must not name a time: each person sees times in their own zone.
    """
    text = " ".join(text.split())[:MAX_NOTE]
    checkout = await get_checkout(database, checkout_id) if text else None
    if checkout is None or not can_write(checkout):
        return None
    return await _add(database, checkout, sender_id=None, text=text, event=event)


async def post_closing(
    database: AsyncDatabase, checkout: dict, *, sender_id: str, line: str, note: str | None
) -> dict | None:
    """When one person ends a checkout after the yes: their optional note to the other, then the app's line
    saying it ended. Posted even though the thread now reads only, so the other person sees why.

    Returns the last thing posted, for `email_new_message`, or None if there's no thread.
    """
    if not thread_kept(checkout):
        return None
    posted = None
    if note and note.strip():
        posted = await _add(database, checkout, sender_id=sender_id, text=note.strip())
    line = " ".join(line.split())[:MAX_NOTE]
    if not line:
        return posted
    return await _add(database, checkout, sender_id=None, text=line, event=event("cancelled", sender_id))


async def email_new_message(database: AsyncDatabase, message: dict) -> None:
    """Email whoever didn't write `message`, at most once per 10 minutes per thread for each person.

    Run it as a background task, so email trouble never fails the request. Respects the email switch.
    """
    checkout = await get_checkout(database, message["checkout_id"])
    # Before the yes, the new-checkout email already told the author; more emails would nudge her to decide.
    if checkout is None or checkout["status"] == REQUESTED:
        return
    sender_id = message["sender_id"]
    sender_name = (await full_names_of(database, [sender_id])).get(sender_id, "") if sender_id else ""
    for person in (checkout["reader_id"], checkout["author_id"]):
        if person == sender_id or not await claim_email_slot(database, checkout["_id"], person):
            continue
        await notify_new_message(
            database,
            message_id=message["_id"],
            checkout_id=checkout["_id"],
            recipient_id=person,
            sender_name=sender_name,
            book_title=checkout["book_title"],
        )


async def mark_read(database: AsyncDatabase, checkout_id: str, user_id: str, seen_up_to: datetime) -> None:
    """This member has seen the thread up to `seen_up_to` (the newest message the page showed).

    Only ever moves forward, and never past now, so a late or odd request can't hide newer messages.
    """
    await database.message_threads.update_one(
        {"_id": checkout_id, "participants": user_id},
        {"$max": {f"read.{_key(user_id)}": min(as_utc(seen_up_to), datetime.now(UTC))}},
    )


async def checkouts_with_new_messages(
    database: AsyncDatabase, user_id: str, checkout_ids: list[str]
) -> set[str]:
    """The checkouts among `checkout_ids` with a message or note this member hasn't read yet.

    For the private "New message" marker on the Checkouts page. Never show it to the other person,
    and never as a count.
    """
    threads = database.message_threads.find(
        {"_id": {"$in": checkout_ids}, "participants": user_id}, {"incoming": 1, "read": 1}
    )
    unread = set()
    async for thread in threads:
        incoming = (thread.get("incoming") or {}).get(user_id)
        read = (thread.get("read") or {}).get(user_id)
        if incoming and (read is None or as_utc(incoming) > as_utc(read)):
            unread.add(thread["_id"])
    return unread


async def claim_email_slot(database: AsyncDatabase, checkout_id: str, user_id: str) -> bool:
    """True, and remembered, if this person may be emailed about this thread now (10-minute gap).

    Claimed in one atomic update, so two messages at the same moment can't both send an email.
    """
    now = datetime.now(UTC)
    claimed = await database.message_threads.find_one_and_update(
        {
            "_id": checkout_id,
            "participants": user_id,
            "$or": [
                {f"emailed.{user_id}": {"$exists": False}},
                {f"emailed.{user_id}": {"$lte": now - EMAIL_GAP}},
            ],
        },
        {"$set": {f"emailed.{_key(user_id)}": now}},
        return_document=ReturnDocument.AFTER,
    )
    return claimed is not None


@on_account_deleted
async def remove_messages_of(database: AsyncDatabase, user_id: str) -> None:
    """When a member deletes their account, every thread they were in goes too, for both people."""
    await database.messages.delete_many({"participants": user_id})
    await database.message_threads.delete_many({"participants": user_id})
