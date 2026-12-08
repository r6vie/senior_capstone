from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from trove.books.models import StoredDesign
from trove.core.models import NonEmptyText, RequestBody

# What a reader sees. Declined and expired both show as "unavailable", so a reader can't tell a no
# from no answer (docs/trove.md §6).
ReaderStatus = Literal["waiting", "accepted", "cancelled", "unavailable", "returned"]
# Authors see their open checkouts, and ones that ended after the yes ("closed": cancelled by either person, or
# a reading that wasn't a Past meet) until they remove them.
AuthorStatus = Literal["waiting", "accepted", "closed"]

# Whose move it is, for the index's private "Your turn" / "Their turn" chips and figures. None when nobody
# owes a step: a time is set and coming up, or the checkout is over.
Turn = Literal["yours", "theirs"]
# The step behind the chip, for the block's foot line (docs/design/decisions.md, 12-07). `step_at` dates it.
#   answer             the author answers a new checkout (step_at: when it closes on its own)
#   asked              the reader waits for that answer (step_at: when they asked)
#   share_times        the author shares when she's free; nobody has offered times yet
#   waiting_for_times  the reader waits for that
#   pick_time          the other person offered times; pick one
#   shared_times       you offered times; they pick
#   scheduled          a time is confirmed and still ahead or under way (step_at: the start)
#   did_you_meet       answer "Did you meet?" (step_at: when the copy returns on its own if nobody does)
#   past_meet          over, and a Past meet
#   closed             over some other way
Step = Literal[
    "answer",
    "asked",
    "share_times",
    "waiting_for_times",
    "pick_time",
    "shared_times",
    "scheduled",
    "did_you_meet",
    "past_meet",
    "closed",
]


# "Did you meet?" (docs/trove.md §8): "met" and "no" end the reading; "not_yet" keeps it open.
MeetAnswer = Literal["met", "not_yet", "no"]


class DidYouMeet(BaseModel):
    """This member's own side of "Did you meet?". Never includes the other person's answer."""

    # True once it's being asked and this member can (still) answer.
    can_answer: bool
    my_answer: MeetAnswer | None


class MeetAnswerRequest(RequestBody):
    answer: MeetAnswer


# The reader card is the note to the author (docs/design/system.md, "Open browsing"): who the reader is and
# what they're trying to figure out. One per checkout, written fresh for each.
MAX_CARD = 1000
MAX_SEED = 300


class CheckoutRequest(RequestBody):
    book_id: NonEmptyText = Field(max_length=100)
    card: NonEmptyText = Field(max_length=MAX_CARD)


class CardQuestionRequest(RequestBody):
    book_id: NonEmptyText = Field(max_length=100)


class CardQuestion(BaseModel):
    """The one question "Help me write it" asks, with the author's first name in it."""

    question: str
    # The author's first name, so the card's placeholder can set it upright.
    author_first_name: str


class CardDraftRequest(RequestBody):
    book_id: NonEmptyText = Field(max_length=100)
    # The reader's answer to the question. The draft is written only from this.
    answer: NonEmptyText = Field(max_length=MAX_CARD)
    # When the checkout started from a search: what the member typed there. Their own words too, so the draft
    # may use it (Josef, 2026-12-06).
    seed: NonEmptyText | None = Field(None, max_length=MAX_SEED)


MAX_AVOID = 3


class StartNoteRequest(RequestBody):
    book_id: NonEmptyText = Field(max_length=100)
    # Starts already offered that the reader asked to replace ("Try another"), newest last.
    avoid: list[Annotated[str, Field(max_length=MAX_CARD)]] = Field(
        default_factory=list, max_length=MAX_AVOID
    )


class StartNote(BaseModel):
    """The Librarian's start for the checkout note, for the reader to edit. Nothing is saved."""

    note: str
    # The author's chapter it draws on ("from your book and her chapter on queues"), if it named one.
    chapter_title: str | None
    # Whether it drew on the reader's own book too (they have one on the shelf).
    from_your_book: bool


class CardDraft(BaseModel):
    """A draft of the card for the reader to edit before sending. Nothing is saved."""

    card: str


MAX_CLOSING_NOTE = 2000  # the same as a message


class CancelRequest(RequestBody):
    # After the yes: an optional note to the other person, posted in the conversation with the line.
    note: str | None = Field(None, max_length=MAX_CLOSING_NOTE)


MAX_REPORT_REASON = 100
MAX_REPORT_DETAILS = 2000


class ReportRequest(RequestBody):
    """Report a problem to the Trove team. Nobody else ever sees it, the other person included."""

    # The reason the member picked. Its wording comes from the screen; reasons aren't designed yet.
    reason: NonEmptyText = Field(max_length=MAX_REPORT_REASON)
    # What happened, in their words.
    details: str | None = Field(None, max_length=MAX_REPORT_DETAILS)
    # Also cancel the meeting (an accepted checkout only), as Cancel does.
    cancel: bool = False
    # Authors only: stop this reader from checking out your book again.
    block: bool = False


class Contact(BaseModel):
    """What the other member chose to share once the author said yes (docs/trove.md §9.1)."""

    email: str
    linkedin_url: str | None
    phone: str | None


class ReadingCheckout(BaseModel):
    """A checkout as its reader sees it."""

    id: str
    book_id: str
    book_title: str
    author_name: str
    # The reader card sent with the checkout.
    card: str
    status: ReaderStatus
    created_at: datetime
    # When an unanswered checkout closes on its own; null once it's answered or closed.
    expires_at: datetime | None
    # The author's contact details, only once they've accepted.
    author_contact: Contact | None = None
    # True when the conversation has something you haven't read. Private to you; never a count.
    new_messages: bool = False
    # The confirmed meeting time (M1), on an accepted checkout once both agreed on one; None until then.
    meeting_start: datetime | None = None
    # Set once "Did you meet?" is being asked (after the meeting time), and after the reading.
    did_you_meet: DidYouMeet | None = None
    turn: Turn | None = None
    step: Step = "closed"
    step_at: datetime | None = None
    # Who cancelled, if it was cancelled: you or the author.
    cancelled_by: Literal["you", "them"] | None = None


class ReaderBook(BaseModel):
    id: str
    title: str
    # The cover design its author chose; null means the art comes from the book's id.
    design: StoredDesign = None


class LendingCheckout(BaseModel):
    """A checkout of your book, as its author sees it."""

    id: str
    book_id: str
    book_title: str
    reader_name: str
    # The reader's own book, if it's on the shelf, so the author can see who's asking.
    reader_book: ReaderBook | None
    # The reader card: who they are and what they're trying to figure out.
    card: str
    status: AuthorStatus
    created_at: datetime
    expires_at: datetime | None
    # The reader's contact details, only once you've accepted.
    reader_contact: Contact | None = None
    # True when the conversation has something you haven't read. Private to you; never a count.
    new_messages: bool = False
    # The confirmed meeting time (M1), on an accepted checkout once both agreed on one; None until then.
    meeting_start: datetime | None = None
    # Set once "Did you meet?" is being asked (after the meeting time).
    did_you_meet: DidYouMeet | None = None
    turn: Turn | None = None
    step: Step = "closed"
    step_at: datetime | None = None
    # Who cancelled, if a checkout that was accepted was cancelled: you or the reader.
    cancelled_by: Literal["you", "them"] | None = None


class ClosedNotice(BaseModel):
    """A checkout that closed because the other person deleted their account. The index shows one line for
    each, once; their name went with their account."""

    id: str
    book_title: str
    # Whether you were the reader of that book, or its author.
    you_were: Literal["reader", "author"]
    closed_at: datetime


class MyCheckouts(BaseModel):
    # Books you've checked out, newest first, without the ones you removed.
    reading: list[ReadingCheckout]
    # Open checkouts of your book, then ones that ended after the yes, newest first, without the ones you removed.
    lending: list[LendingCheckout]
    # The private figures on the heading line: your open checkouts on each side of the turn. Never shown to
    # anyone else.
    your_turn: int = 0
    their_turn: int = 0
    # Checkouts closed by the other person deleting their account, until dismissed or for 14 days at most.
    closed: list[ClosedNotice] = []


class PastMeet(BaseModel):
    """Someone you met through a checkout (docs/trove.md §8). Both people get one."""

    checkout_id: str
    # The book that was checked out.
    book_title: str
    # Whether you were the one who checked out the book, or its author.
    you_were: Literal["reader", "author"]
    other_name: str
    # The other person's own book, if it's on the shelf.
    other_book: ReaderBook | None
    # Their contact details stay available after a meeting.
    contact: Contact | None
    met_on: datetime
    # You can still give your own answer if you haven't (for example, "no" if you didn't meet).
    did_you_meet: DidYouMeet
