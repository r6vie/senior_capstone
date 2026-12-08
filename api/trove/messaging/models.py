from datetime import UTC, datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, Field

from trove.core.models import NonEmptyText, RequestBody

MAX_MESSAGE = 2000

# "checkout_note": the reader's note from checking out, always first. "note": a line the app posted,
# such as a confirmed meeting time. "message": something one of the two people wrote.
MessageKind = Literal["checkout_note", "message", "note"]


class MessageRequest(RequestBody):
    text: NonEmptyText = Field(max_length=MAX_MESSAGE)


def _with_zone(value: datetime) -> datetime:
    if value.tzinfo is None:
        raise ValueError("Include a time zone.")
    return value.astimezone(UTC)


class ReadRequest(RequestBody):
    # The `sent_at` of the newest message the page showed. Messages that arrive after it stay new, even
    # if the page is marked read a moment later. Request bodies are strict, which would reject the ISO
    # text a browser sends for a time, so this one field isn't.
    seen_up_to: Annotated[datetime, Field(strict=False), AfterValidator(_with_zone)]


# The step an app note records (`event` on a note):
#   cancelled          the checkout was cancelled after the yes
#   free_time_shared   free time shared for the first time
#   free_time_changed  free time changed; `at` is the confirmed half-hour this put off, if it did
#   time_confirmed     a half-hour was picked (`at`)
#   time_moved         the confirmed half-hour was moved (`at` is the new one)
#   link_added         a video link was added
NoteEventKind = Literal[
    "cancelled", "free_time_shared", "free_time_changed", "time_confirmed", "time_moved", "link_added"
]


class NoteEvent(BaseModel):
    kind: NoteEventKind
    # Whether you took the step.
    by_me: bool
    at: datetime | None = None


class Message(BaseModel):
    id: str
    kind: MessageKind
    # True if you wrote it. Notes are from the app, so they're never yours.
    from_me: bool
    # Who wrote it; empty for app notes.
    sender_name: str
    text: str
    sent_at: datetime
    # On app notes that record a step: what it was, so the screen can word it for you, in your own time zone.
    event: NoteEvent | None = None


class Thread(BaseModel):
    checkout_id: str
    book_title: str
    # The other person on the checkout.
    other_name: str
    # False once the thread is read-only history.
    can_write: bool
    # After a Past meet the two can still write for a week of thanks; this is when that ends. Null otherwise.
    open_until: datetime | None = None
    messages: list[Message]
