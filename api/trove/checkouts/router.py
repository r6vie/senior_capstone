import asyncio
from dataclasses import dataclass, field
from datetime import UTC, datetime

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response
from pymongo.asynchronous.database import AsyncDatabase

from trove.ai.client import get_claude
from trove.auth.service import (
    ContactDetailsResponse,
    contact_details_of_many,
    full_names_of,
    get_current_user,
    limit_attempts,
)
from trove.books.service import ON_SHELF, get_book_of, shelf_books_of
from trove.checkouts import service
from trove.checkouts.models import (
    CancelRequest,
    CardDraft,
    CardDraftRequest,
    CardQuestion,
    CardQuestionRequest,
    CheckoutRequest,
    ClosedNotice,
    Contact,
    DidYouMeet,
    LendingCheckout,
    MeetAnswerRequest,
    MyCheckouts,
    PastMeet,
    ReaderBook,
    ReadingCheckout,
    ReportRequest,
    StartNote,
    StartNoteRequest,
)
from trove.checkouts.service import CardNotWritten, CheckoutRefused
from trove.core.database import get_database
from trove.interview.service import ask_after_reading
from trove.messaging.service import checkouts_with_new_messages, email_new_message, post_closing
from trove.notifications.service import notify_checkout_accepted, notify_checkout_requested

router = APIRouter(prefix="/checkouts", tags=["Checkouts"])

READER_STATUS = {
    service.REQUESTED: "waiting",
    service.ACCEPTED: "accepted",
    service.CANCELLED: "cancelled",
    service.DECLINED: "unavailable",
    service.EXPIRED: "unavailable",
    service.RETURNED: "returned",
}


def refused(error: CheckoutRefused) -> HTTPException:
    return HTTPException(status_code=error.status_code, detail=error.detail)


def reveals(checkout: dict) -> bool:
    """Whether contact details show on this checkout: accepted, or a Past meet afterwards (C2, C4).

    Read fresh each time, so a change in Settings shows up, and nothing is copied onto the checkout.
    After the reading they stay for a Past meet (docs/trove.md §8), and go if the two didn't meet.
    """
    return checkout["status"] == service.ACCEPTED or service.is_past_meet(checkout)


def meet_view(checkout: dict, user_id: str, due: datetime | None) -> DidYouMeet | None:
    """This member's side of "Did you meet?": None until it's asked (after the meeting time, `due`)."""
    mine = service.my_answer(checkout, user_id)
    if checkout["status"] == service.RETURNED:
        return DidYouMeet(can_answer=mine not in service.FINAL_ANSWERS, my_answer=mine)
    if checkout["status"] != service.ACCEPTED or due is None or datetime.now(UTC) < due:
        return None
    return DidYouMeet(can_answer=True, my_answer=mine)


@dataclass
class Lookups:
    """Everything a list of checkouts shows about the other people in them, read in one go: each kind of
    data is one database trip, and the trips run at the same time, however many checkouts there are."""

    names: dict[str, str] = field(default_factory=dict)
    contacts: dict[str, ContactDetailsResponse] = field(default_factory=dict)
    books: dict[str, dict] = field(default_factory=dict)
    due: dict[str, datetime] = field(default_factory=dict)
    starts: dict[str, datetime] = field(default_factory=dict)
    meetings: dict[str, dict] = field(default_factory=dict)

    @classmethod
    async def load(
        cls, database: AsyncDatabase, checkouts: list[dict], others: list[str], *, books: bool = False
    ) -> "Lookups":
        if not checkouts:
            # An empty list shows nobody, so there's nothing to look up.
            return cls()
        revealed = list(
            {other for checkout, other in zip(checkouts, others, strict=True) if reveals(checkout)}
        )

        async def nothing() -> dict:
            return {}

        names, contacts, shelf, meetings = await asyncio.gather(
            full_names_of(database, list(set(others))),
            contact_details_of_many(database, revealed) if revealed else nothing(),
            shelf_books_of(database, list(set(others))) if books else nothing(),
            service.meetings_of(database, checkouts),
        )
        starts = {
            checkout_id: service.as_utc(meeting["start"])
            for checkout_id, meeting in meetings.items()
            if meeting.get("start")
        }
        return cls(
            names=names,
            contacts=contacts,
            books=shelf,
            due=service.due_times(checkouts, meetings),
            starts=starts,
            meetings=meetings,
        )

    def turn(self, checkout: dict, user_id: str, now: datetime) -> dict:
        turn, step, step_at = service.turn_of(
            checkout,
            user_id,
            due=self.due.get(checkout["_id"]),
            meeting=self.meetings.get(checkout["_id"]),
            now=now,
        )
        return {"turn": turn, "step": step, "step_at": step_at}

    def meeting_start(self, checkout: dict) -> datetime | None:
        """The confirmed time, only while the checkout is accepted: after the reading it's history."""
        return self.starts.get(checkout["_id"]) if checkout["status"] == service.ACCEPTED else None

    def contact(self, checkout: dict, other_id: str) -> Contact | None:
        details = self.contacts.get(other_id) if reveals(checkout) else None
        return Contact.model_validate(details.model_dump()) if details else None

    def book(self, other_id: str) -> ReaderBook | None:
        book = self.books.get(other_id)
        return ReaderBook(id=book["_id"], title=book["title"], design=book.get("design")) if book else None


def cancelled_by(checkout: dict, user_id: str) -> str | None:
    if checkout["status"] != service.CANCELLED or not checkout.get("cancelled_by"):
        return None
    return "you" if checkout["cancelled_by"] == user_id else "them"


async def reading_views(database: AsyncDatabase, checkouts: list[dict]) -> list[ReadingCheckout]:
    authors = [checkout["author_id"] for checkout in checkouts]
    found = await Lookups.load(database, checkouts, authors)
    now = datetime.now(UTC)
    return [
        ReadingCheckout(
            id=checkout["_id"],
            book_id=checkout["book_id"],
            book_title=checkout["book_title"],
            # Authors' current names; the name saved on the checkout covers sample books with no account.
            author_name=found.names.get(checkout["author_id"]) or checkout["author_name"],
            card=service.card_of(checkout),
            status=READER_STATUS[checkout["status"]],
            created_at=checkout["created_at"],
            expires_at=checkout["expires_at"] if checkout["status"] == service.REQUESTED else None,
            author_contact=found.contact(checkout, checkout["author_id"]),
            did_you_meet=meet_view(checkout, checkout["reader_id"], found.due.get(checkout["_id"])),
            meeting_start=found.meeting_start(checkout),
            cancelled_by=cancelled_by(checkout, checkout["reader_id"]),
            **found.turn(checkout, checkout["reader_id"], now),
        )
        for checkout in checkouts
    ]


def author_status(checkout: dict) -> str:
    if checkout["status"] == service.ACCEPTED:
        return "accepted"
    return "waiting" if checkout["status"] == service.REQUESTED else "closed"


async def lending_views(database: AsyncDatabase, checkouts: list[dict]) -> list[LendingCheckout]:
    readers = [checkout["reader_id"] for checkout in checkouts]
    found = await Lookups.load(database, checkouts, readers, books=True)
    now = datetime.now(UTC)
    return [
        LendingCheckout(
            id=checkout["_id"],
            book_id=checkout["book_id"],
            book_title=checkout["book_title"],
            reader_name=found.names.get(checkout["reader_id"], ""),
            reader_book=found.book(checkout["reader_id"]),
            card=service.card_of(checkout),
            status=author_status(checkout),
            created_at=checkout["created_at"],
            expires_at=checkout["expires_at"] if checkout["status"] == service.REQUESTED else None,
            reader_contact=found.contact(checkout, checkout["reader_id"]),
            did_you_meet=meet_view(checkout, checkout["author_id"], found.due.get(checkout["_id"])),
            meeting_start=found.meeting_start(checkout),
            cancelled_by=cancelled_by(checkout, checkout["author_id"]),
            **found.turn(checkout, checkout["author_id"], now),
        )
        for checkout in checkouts
    ]


@router.post("", response_model=ReadingCheckout, status_code=201)
async def check_out(
    data: CheckoutRequest,
    background_tasks: BackgroundTasks,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
) -> ReadingCheckout:
    """Check out a book with a reader card: who you are and what you're trying to figure out. You needn't
    have a book of your own; you can have 3 open checkouts at a time."""
    try:
        checkout = await service.check_out(
            database, reader_id=user["_id"], book_id=data.book_id, card=data.card
        )
    except CheckoutRefused as error:
        raise refused(error) from None
    reader_name = (await full_names_of(database, [user["_id"]])).get(user["_id"], user["first_name"])
    background_tasks.add_task(
        notify_checkout_requested,
        database,
        checkout_id=checkout["_id"],
        author_id=checkout["author_id"],
        reader_name=reader_name,
        book_title=checkout["book_title"],
        message=service.card_of(checkout),
        # From the checkout rules, so the email can't drift from them.
        answer_days=service.ANSWER_DAYS,
    )
    return (await reading_views(database, [checkout]))[0]


@router.post("/card/question", response_model=CardQuestion)
async def card_question(
    data: CardQuestionRequest,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
) -> CardQuestion:
    """ "Help me write it", step one: the one question to answer, with the author's first name in it."""
    try:
        _, first_name = await service.card_book(database, data.book_id, user["_id"])
    except CheckoutRefused as error:
        raise refused(error) from None
    return CardQuestion(
        question=service.CARD_QUESTION.format(first_name=first_name), author_first_name=first_name
    )


@router.post("/card/draft", response_model=CardDraft)
async def card_draft(
    data: CardDraftRequest,
    request: Request,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
    claude=Depends(get_claude),
) -> CardDraft:
    """ "Help me write it", step two: a draft of the card written only from your answer, for you to edit.
    Nothing is saved or sent. 422 when the answer gave nothing to write from; 503 when the Librarian
    couldn't write just now (the reader can write the card themselves)."""
    await limit_attempts(request, database, f"card-draft:{user['_id']}", limit=20, seconds=3600)
    try:
        book, first_name = await service.card_book(database, data.book_id, user["_id"])
    except CheckoutRefused as error:
        raise refused(error) from None
    try:
        card = await service.draft_card(
            claude, book=book, first_name=first_name, answer=data.answer, seed=data.seed
        )
    except CardNotWritten as error:
        if error.empty:
            raise HTTPException(
                status_code=422, detail="There wasn't enough in that to write from. Add a little more."
            ) from None
        raise HTTPException(
            status_code=503,
            detail="The Librarian couldn't write a draft just now. Try again, or write it yourself.",
        ) from None
    return CardDraft(card=card)


@router.post("/start-note", response_model=StartNote)
async def start_note(
    data: StartNoteRequest,
    request: Request,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
    claude=Depends(get_claude),
) -> StartNote:
    """The Librarian's start for your checkout note, written only from your own book (if it's on the shelf)
    and the author's chapters. Nothing is saved or sent. When the reader asks for a start again ("Ask the
    Librarian for a start"), pass the starts already offered in `avoid` to get a different one. 503 when the Librarian couldn't write one just now."""
    await limit_attempts(request, database, f"start-note:{user['_id']}", limit=20, seconds=3600)
    try:
        book, first_name = await service.card_book(database, data.book_id, user["_id"])
    except CheckoutRefused as error:
        raise refused(error) from None
    own = await get_book_of(database, user["_id"])
    reader_book = own if own and own.get("status") == ON_SHELF else None
    try:
        note, chapter_title = await service.write_start(
            claude, book=book, first_name=first_name, reader_book=reader_book, avoid=data.avoid
        )
    except CardNotWritten:
        raise HTTPException(status_code=503, detail="I couldn't write a start just now.") from None
    return StartNote(note=note, chapter_title=chapter_title, from_your_book=reader_book is not None)


@router.get("", response_model=MyCheckouts)
async def my_checkouts(
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
) -> MyCheckouts:
    """Books you've checked out, and checkouts of your book, each with whose turn it is; your private turn
    figures; and checkouts closed because the other person left Trove (shown once)."""
    reading, lending = await service.checkouts_page_of(database, user["_id"])
    ids = [checkout["_id"] for checkout in [*reading, *lending]]
    reading_list, lending_list, unread, notices = await asyncio.gather(
        reading_views(database, reading),
        lending_views(database, lending),
        checkouts_with_new_messages(database, user["_id"], ids),
        service.closed_notices(database, user["_id"]),
    )
    items = [*reading_list, *lending_list]
    for item in items:
        item.new_messages = item.id in unread
    return MyCheckouts(
        reading=reading_list,
        lending=lending_list,
        your_turn=sum(item.turn == "yours" for item in items),
        their_turn=sum(item.turn == "theirs" for item in items),
        closed=[
            ClosedNotice(
                id=notice["_id"],
                book_title=notice["book_title"],
                you_were="reader" if notice["reader_id"] == user["_id"] else "author",
                closed_at=service.as_utc(notice["closed_at"]),
            )
            for notice in notices
        ],
    )


async def end_after_yes(
    database: AsyncDatabase,
    background_tasks: BackgroundTasks,
    checkout_id: str,
    user: dict,
    note: str | None,
) -> None:
    """Cancel for either person; after the yes, the conversation gets their note and a line saying it ended,
    and the other person is emailed about it like any new message."""
    checkout = await service.cancel_any(database, checkout_id, user["_id"])
    if not service.is_closed_after_yes(checkout):
        return
    name = (await full_names_of(database, [user["_id"]])).get(user["_id"]) or user["first_name"]
    posted = await post_closing(
        database, checkout, sender_id=user["_id"], line=f"{name} cancelled this checkout.", note=note
    )
    if posted:
        background_tasks.add_task(email_new_message, database, posted)


@router.post("/{checkout_id}/cancel", status_code=204, response_class=Response)
async def cancel(
    checkout_id: str,
    background_tasks: BackgroundTasks,
    data: CancelRequest | None = None,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
) -> Response:
    """Cancel a checkout. Before the yes, the reader withdraws it. After the yes, either of you can: it ends,
    the copy returns, and the conversation keeps your optional note and a line saying so, then reads only."""
    try:
        await end_after_yes(database, background_tasks, checkout_id, user, data.note if data else None)
    except CheckoutRefused as error:
        raise refused(error) from None
    return Response(status_code=204)


@router.post("/{checkout_id}/report", status_code=204, response_class=Response)
async def report(
    checkout_id: str,
    data: ReportRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
) -> Response:
    """Report a problem to the Trove team. Only the team sees it. Authors can also stop this reader from
    checking out their book again, and either of you can also cancel an accepted checkout."""
    await limit_attempts(request, database, f"checkout-report:{user['_id']}", limit=10, seconds=86400)
    checkout = await service.get_checkout_for(database, checkout_id, user["_id"])
    if checkout is None:
        raise HTTPException(status_code=404, detail="We couldn't find that checkout.")
    if data.cancel and checkout["status"] != service.ACCEPTED:
        raise HTTPException(status_code=409, detail="There's no meeting to cancel.")
    try:
        await service.report(
            database, checkout, user["_id"], reason=data.reason, details=data.details, block=data.block
        )
        if data.cancel:
            # The report stays private: the conversation gets only the line, never the report's words.
            await end_after_yes(database, background_tasks, checkout_id, user, None)
    except CheckoutRefused as error:
        raise refused(error) from None
    return Response(status_code=204)


@router.post("/{checkout_id}/hide", status_code=204, response_class=Response)
async def hide(
    checkout_id: str,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
) -> Response:
    """Remove a closed checkout or a Past meet from your own index. The other person keeps theirs."""
    try:
        await service.hide(database, checkout_id, user["_id"])
    except CheckoutRefused as error:
        raise refused(error) from None
    return Response(status_code=204)


@router.post("/{checkout_id}/accept", response_model=LendingCheckout)
async def accept(
    checkout_id: str,
    background_tasks: BackgroundTasks,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
) -> LendingCheckout:
    """Say yes to a checkout of your book. Both of you now see each other's contact details."""
    try:
        checkout = await service.accept(database, checkout_id, user["_id"])
    except CheckoutRefused as error:
        raise refused(error) from None
    names = await full_names_of(database, [checkout["reader_id"], checkout["author_id"]])
    background_tasks.add_task(
        notify_checkout_accepted,
        database,
        checkout_id=checkout["_id"],
        reader_id=checkout["reader_id"],
        author_id=checkout["author_id"],
        # Fallbacks so a subject line never starts with an empty name.
        reader_name=names.get(checkout["reader_id"]) or "A reader",
        author_name=names.get(checkout["author_id"]) or checkout["author_name"] or "The author",
        book_title=checkout["book_title"],
    )
    return (await lending_views(database, [checkout]))[0]


@router.post("/{checkout_id}/decline", status_code=204, response_class=Response)
async def decline(
    checkout_id: str,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
) -> Response:
    """Say no to a checkout of your book. The reader sees "this book isn't available right now"."""
    try:
        await service.decline(database, checkout_id, user["_id"])
    except CheckoutRefused as error:
        raise refused(error) from None
    return Response(status_code=204)


@router.post("/{checkout_id}/met", response_model=DidYouMeet)
async def did_you_meet(
    checkout_id: str,
    data: MeetAnswerRequest,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
) -> DidYouMeet:
    """Answer "Did you meet?" for yourself. Your answer is never shown to the other person."""
    try:
        checkout = await service.answer_did_you_meet(database, checkout_id, user["_id"], data.answer)
    except CheckoutRefused as error:
        raise refused(error) from None
    if service.is_past_meet(checkout):
        # Each reading grows the book (I6): the author gets one quick question. Safe to call again.
        await ask_after_reading(database, checkout["author_id"], checkout["_id"])
    due = (await service.question_due_times(database, [checkout])).get(checkout["_id"])
    view = meet_view(checkout, user["_id"], due)
    return view or DidYouMeet(can_answer=False, my_answer=service.my_answer(checkout, user["_id"]))


@router.get("/past-meets", response_model=list[PastMeet])
async def past_meets(
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
) -> list[PastMeet]:
    """The people you've met through checkouts, newest first, with their contact details."""
    checkouts = await service.past_meet_checkouts(database, user["_id"])
    others = [c["author_id"] if c["reader_id"] == user["_id"] else c["reader_id"] for c in checkouts]
    found = await Lookups.load(database, checkouts, others, books=True)
    meets = [
        PastMeet(
            checkout_id=checkout["_id"],
            book_title=checkout["book_title"],
            you_were="reader" if checkout["reader_id"] == user["_id"] else "author",
            other_name=found.names.get(other)
            or (checkout["author_name"] if other == checkout["author_id"] else ""),
            other_book=found.book(other),
            contact=found.contact(checkout, other),
            met_on=service.as_utc(checkout["returned_at"]),
            did_you_meet=meet_view(checkout, user["_id"], found.due.get(checkout["_id"])),
        )
        for checkout, other in zip(checkouts, others, strict=True)
    ]
    return meets
