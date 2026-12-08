from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from trove.books.models import StoredDesign
from trove.checkouts.ends import End
from trove.core.models import NonEmptyText, RequestBody
from trove.meetings.models import MAX_STRETCHES, StretchIn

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
    # Starts already offered, sent when the reader asks the Librarian for a start again, newest last.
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
    # Whether it drew on an earlier checkout of this book between the two (Check out again, board F7: "I've
    # started one from your last talk and her chapters.").
    from_last_time: bool = False


class CardDraft(BaseModel):
    """A draft of the card for the reader to edit before sending. Nothing is saved."""

    card: str


class AcceptRequest(RequestBody):
    # "Say yes and send these" (board A4): the author's free time, painted as she says yes. Optional, so a yes
    # can still come before she paints it.
    stretches: list[StretchIn] = Field(default_factory=list, max_length=MAX_STRETCHES)


MAX_CLOSING_NOTE = 1000  # the same as a message


class CancelRequest(RequestBody):
    # After the yes: an optional note to the other person, posted in the conversation with the line.
    note: str | None = Field(None, max_length=MAX_CLOSING_NOTE)


MAX_REPORT_DETAILS = 2000

# The report's reasons (boards E5, E6), worded on the screen with the other person's first name:
#   didnt_come     "<Name> didn't come to the meeting"
#   uncomfortable  "Something <Name> said or did made me uncomfortable"
#   selling        "<Name> is selling something"
#   other          "Something else"
ReportReason = Literal["didnt_come", "uncomfortable", "selling", "other"]


class ReportRequest(RequestBody):
    """Report a problem to the Trove team. Nobody else ever sees it, the other person included."""

    reason: ReportReason
    # What happened, in their words.
    details: str | None = Field(None, max_length=MAX_REPORT_DETAILS)
    # Also cancel the meeting: the checkout closes for both at once and the copy returns (board E8). On a
    # checkout that's already over, its conversation closes.
    cancel: bool = False
    # Authors only: stop this reader from checking out your book again. Closes the checkout as `cancel` does.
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
    # How it ended, as you're shown it (the ends table, ends.py); null while it's open. A reader the author
    # blocked sees "unavailable", like a decline.
    ended: End | None = None
    ended_at: datetime | None = None
    # You closed it with a report ("Closed · You reported a problem"). The other person only sees it closed.
    you_reported: bool = False
    # The meeting's link and place, once a time is confirmed (the index's hero: "6:00 to 6:30 PM · Google Meet").
    meeting_link: str | None = None
    meeting_place: str | None = None
    # "Update my calendar": the time changed since you last downloaded the invite (board C2).
    calendar_stale: bool = False
    # Once it ended: the time that had been confirmed, for the end card ("It was Thursday, December 10").
    meeting_was: datetime | None = None
    # Check out again shows on your end card (only once allowed: 30 days after a decline, a lapse or a Past
    # meet; never after a report or a block; no countdown).
    can_check_out_again: bool = False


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
    # You blocked this reader from your book and can undo it (a quiet Unblock: POST /checkouts/{id}/unblock).
    can_unblock: bool = False
    # How it ended, as you're shown it (the ends table, ends.py); null while it's open. A reader the author
    # blocked sees "unavailable", like a decline.
    ended: End | None = None
    ended_at: datetime | None = None
    # You closed it with a report ("Closed · You reported a problem"). The other person only sees it closed.
    you_reported: bool = False
    # The meeting's link and place, once a time is confirmed (the index's hero: "6:00 to 6:30 PM · Google Meet").
    meeting_link: str | None = None
    meeting_place: str | None = None
    # "Update my calendar": the time changed since you last downloaded the invite (board C2).
    calendar_stale: bool = False
    # Once it ended: the time that had been confirmed, for the end card ("It was Thursday, December 10").
    meeting_was: datetime | None = None


class ClosedNotice(BaseModel):
    """A checkout that closed because the other person deleted their account. The index shows one line for
    each: "A checkout with <other_name> was closed." """

    id: str
    book_title: str
    # The full name of the person who left.
    other_name: str = ""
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
    # The index's hero, "Next reading": the id of the accepted checkout (in `reading` or `lending`) with the
    # earliest confirmed time, so a reading just over (Did you meet?) leads until it's answered. Null if none.
    next_reading: str | None = None


class CheckoutPage(BaseModel):
    """One checkout's page (/checkouts/:id), for either side. After Check out again it's the newest checkout
    of the conversation, whichever of its ids was asked for."""

    you_are: Literal["reader", "author"]
    reading: ReadingCheckout | None = None
    lending: LendingCheckout | None = None


class CheckoutOpening(BaseModel):
    """What pressing Check out on a book opens (board S)."""

    # Your latest checkout of this book: its page is where the new one starts, under a New checkout rule, or
    # it's still open. Null if you've never checked it out.
    checkout_id: str | None
    # Whether that one is still open (then there's nothing to start; open its page).
    open: bool = False
    # Why a new checkout can't start now: S5 "too_many" (three open), S6 "unavailable". Null if it can.
    refused: Literal["too_many", "unavailable"] | None = None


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
