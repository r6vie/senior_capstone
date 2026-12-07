from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from trove.books.models import StoredDesign
from trove.core.models import NonEmptyText, RequestBody

# What a reader sees. Declined and expired both show as "unavailable", so a reader can't tell a no
# from no answer (docs/trove.md §6).
ReaderStatus = Literal["waiting", "accepted", "cancelled", "unavailable", "returned"]
# Authors see only their open checkouts.
AuthorStatus = Literal["waiting", "accepted"]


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


class CardDraft(BaseModel):
    """A draft of the card for the reader to edit before sending. Nothing is saved."""

    card: str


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


class MyCheckouts(BaseModel):
    # Books you've checked out, newest first.
    reading: list[ReadingCheckout]
    # Open checkouts of your book, newest first.
    lending: list[LendingCheckout]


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
