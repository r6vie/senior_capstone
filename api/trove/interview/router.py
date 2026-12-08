from fastapi import APIRouter, BackgroundTasks, Depends
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pymongo.asynchronous.database import AsyncDatabase

from trove.ai.client import Claude, get_claude, optional_claude
from trove.auth.service import get_current_user
from trove.books.models import MyBookResponse
from trove.core.database import get_database
from trove.discovery.service import refresh_search_concepts
from trove.interview import service
from trove.interview.models import (
    AnswerRequest,
    ChooseTitleRequest,
    FinalNotesResponse,
    FinishRequest,
    InterviewResponse,
    NextQuestionResponse,
    NotesRequest,
    NotesResponse,
    ReadingAnswerRequest,
    ReadingQuestionResponse,
    RemovalRequest,
    RevisionChoicesRequest,
    RevisionRequest,
    SkipRequest,
    SparkRequest,
    SparkResponse,
    StaleQuestionResponse,
    StartRequest,
    TitleRequest,
)
from trove.interview.service import interview_view

router = APIRouter(prefix="/interview", tags=["Interview"])
STALE_QUESTION_RESPONSES = {409: {"model": StaleQuestionResponse}}


def stale_question(error: service.StaleQuestion) -> JSONResponse:
    """The current state comes with the 409, so the client can move to the question that's waiting."""
    body = StaleQuestionResponse(
        detail=error.detail, interview=interview_view(error.interview), already_saved=error.already_saved
    )
    return JSONResponse(status_code=409, content=jsonable_encoder(body))


@router.post("", response_model=InterviewResponse, status_code=201)
async def start(
    data: StartRequest,
    background: BackgroundTasks,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
    claude: Claude = Depends(get_claude),
) -> InterviewResponse:
    """Start the interview and get the first question, at once: it is one of a few fixed ones. The second is
    written while the member answers it. A member with a book can't start again (409)."""
    return interview_view(await service.start(database, user, data.resume_pdf, background, claude))


@router.get("", response_model=InterviewResponse | None)
async def current(
    background: BackgroundTasks,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
    claude: Claude | None = Depends(optional_claude),
) -> InterviewResponse | None:
    """The member's interview, for resuming where they left off, or null before they start. If writing
    proposed changes failed, a return tries once more on its own."""
    return await service.current_view(database, user, claude, background)


@router.post("/question", response_model=InterviewResponse)
async def ask_again(
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
    claude: Claude = Depends(get_claude),
) -> InterviewResponse:
    """Write the waiting question again after a failed attempt (a 502, or `question` is null)."""
    return interview_view(await service.ask_again(database, claude, user))


@router.post("/answers", response_model=InterviewResponse, responses=STALE_QUESTION_RESPONSES)
async def answer(
    data: AnswerRequest,
    background: BackgroundTasks,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
    claude: Claude = Depends(get_claude),
) -> InterviewResponse:
    """Answer the waiting question. The answer is saved first, then the next question is written. The
    question My book drew for the next round (GET /interview/next-question) counts as waiting: answering it
    opens the round with that answer saved, and the Librarian's following question comes back. In the Sweep that
    question was written while the member answered, so it comes back at once. The Librarian's last look at the
    answer isn't waited for: GET /interview/notes/final has it."""
    try:
        return interview_view(
            await service.answer(
                database, claude, user, data.answer, question_id=data.question_id, background=background
            )
        )
    except service.StaleQuestion as error:
        return stale_question(error)


@router.post("/skip", response_model=InterviewResponse, responses=STALE_QUESTION_RESPONSES)
async def skip(
    data: SkipRequest,
    background: BackgroundTasks,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
    claude: Claude = Depends(get_claude),
) -> InterviewResponse:
    """Skip the waiting question and get the next one. Not on the Shape step (409). A skip on one of the fixed
    first questions asks another fixed one at once."""
    try:
        return interview_view(await service.skip(database, claude, user, data.question_id, background))
    except service.StaleQuestion as error:
        return stale_question(error)


@router.post("/notes", response_model=NotesResponse)
async def notes(
    data: NotesRequest,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
    claude: Claude | None = Depends(optional_claude),
) -> NotesResponse:
    """The Librarian reads the answer as it's typed: red-pencil marks to keep, add and erase.
    Call on a pause, a finished sentence or about 7 new words, never per keystroke, and drop a reply
    once the member has moved to another question. It never fails for want of AI: it just adds nothing.
    409 if `question_id` isn't the question waiting."""
    return await service.notes(database, claude, user, data)


@router.get("/notes/final", response_model=FinalNotesResponse)
async def final_notes(
    question_id: str,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
) -> FinalNotesResponse:
    """The Librarian's last look at the answer to `question_id`, made while the next question is written.
    Ask for it alongside POST /interview/answers: it waits up to about 8 seconds for the look. Never an
    error: `none` when there's nothing to add, `pending` if it's still being written."""
    return await service.final_notes_of(database, user, question_id)


@router.post("/finish", response_model=InterviewResponse, responses=STALE_QUESTION_RESPONSES)
async def finish(
    background: BackgroundTasks,
    data: FinishRequest | None = None,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
    claude: Claude = Depends(get_claude),
) -> InterviewResponse:
    """Once the Librarian is done (`ready_for_reveal`), start the book: stage goes to `drafting`, and the three
    titles are written in the background (`step_status`). The first interview can't be ended before that (409).
    With too little material it says `needs_more` instead. In a round of adding, end the round: the proposed
    changes are written in the background (`revision_status`); `answer` is saved first as the answer to the
    waiting question, with no question after it. After a failed write, try again."""
    try:
        return interview_view(
            await service.finish(
                database,
                claude,
                user,
                background,
                data.answer if data else None,
                data.question_id if data else None,
            )
        )
    except service.StaleQuestion as error:
        return stale_question(error)


@router.post("/title", response_model=InterviewResponse)
async def choose_title(
    data: ChooseTitleRequest,
    background: BackgroundTasks,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
    claude: Claude = Depends(get_claude),
) -> InterviewResponse:
    """Choose one of the three titles (`titles[0]` is the Librarian's lead), and the cover design shown with it.
    There is one inside of the book, written while the titles are shown (`inside_ready`). When it's ready,
    the stage goes straight to `reviewing`. Otherwise it goes to `finishing` until it is (`step_status`); the
    title never changes what's inside. `custom_title`, the member's own, is used in place of `title` when sent.
    After a failure, send this again."""
    chosen = await service.choose_title(
        database, claude, user, data.title, background, design=data.design, custom_title=data.custom_title
    )
    return await service.view_with_book(database, chosen)


@router.delete("/book/chapters/{chapter_id}", response_model=MyBookResponse)
async def remove_chapter(
    chapter_id: str,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
    claude: Claude = Depends(get_claude),
) -> MyBookResponse:
    """Remove a chapter from the draft. The blurb is rewritten for the chapters that are left."""
    return await service.remove_chapter(database, claude, user, chapter_id)


@router.post("/book/title", response_model=MyBookResponse)
async def change_title(
    data: TitleRequest,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
) -> MyBookResponse:
    """Change to another of the three titles (`titles`). Only the title changes; nothing is rewritten."""
    return await service.change_title(database, user, data.title)


@router.post("/book/shelve", response_model=MyBookResponse)
async def put_on_shelf(
    background: BackgroundTasks,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
    claude: Claude | None = Depends(optional_claude),
) -> MyBookResponse:
    """Put the finished book on the shelf. The interview is then done."""
    shelved = await service.put_on_shelf(database, user)
    # Its search concepts, written in the background (discovery/concepts.py).
    background.add_task(refresh_search_concepts, database, claude, user["_id"])
    return shelved


@router.get("/next-question", response_model=NextQuestionResponse | None)
async def next_question(
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
    claude: Claude | None = Depends(optional_claude),
) -> NextQuestionResponse | None:
    """The Librarian's next question for My book: the one waiting in an open round, or the first of the
    next round, drawn once ahead of time and kept until it's answered or the book changes. Null when there's
    none to show: no book on the shelf, a draft, changes being written or waiting, or no question could be
    written just now (no error: the block falls back to its line)."""
    return await service.next_question(database, claude, user)


@router.post("/reopen", response_model=InterviewResponse)
async def reopen(
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
    claude: Claude = Depends(get_claude),
) -> InterviewResponse:
    """Add to a book on the shelf: a short new round of questions. The book doesn't change yet."""
    return interview_view(await service.reopen(database, claude, user))


@router.put("/revision/choices", response_model=InterviewResponse)
async def save_revision_choices(
    data: RevisionChoicesRequest,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
) -> InterviewResponse:
    """Save which changes are approved so far, as they're pressed. Nothing is applied."""
    return interview_view(await service.save_choices(database, user, data.approved))


@router.post("/revision/blurb", response_model=InterviewResponse)
async def revision_blurb(
    background: BackgroundTasks,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
    claude: Claude = Depends(get_claude),
) -> InterviewResponse:
    """Get the back cover for the saved choices, to read before confirming (`selection_blurb_status`).
    Written in the background when it has to be. Also the retry after `failed` or `stale`."""
    return interview_view(await service.start_selection_blurb(database, claude, user, background))


@router.post("/revision", response_model=MyBookResponse)
async def apply_revision(
    data: RevisionRequest,
    background: BackgroundTasks,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
    claude: Claude | None = Depends(optional_claude),
) -> MyBookResponse:
    """Apply the approved changes to the book on the shelf. The rest are dropped and not proposed
    again. A reading answer saved meanwhile then gets its own proposal."""
    revised = await service.apply_revision(database, claude, user, data.approved, data.blurb, background)
    background.add_task(refresh_search_concepts, database, claude, user["_id"])
    return revised


@router.post("/removal", response_model=InterviewResponse)
async def propose_removal(
    data: RemovalRequest,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
) -> InterviewResponse:
    """Propose taking a chapter out of a book on the shelf. Confirmed like any change. 409 at three chapters."""
    return interview_view(await service.propose_removal(database, user, data.chapter_id))


@router.post("/removal/cancel", response_model=InterviewResponse)
async def cancel_removal(
    background: BackgroundTasks,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
    claude: Claude | None = Depends(optional_claude),
) -> InterviewResponse:
    """Back out of a removal the member started. Back to `done`, with nothing recorded as declined."""
    return interview_view(await service.cancel_removal(database, claude, user, background))


@router.post("/book/undo", response_model=MyBookResponse)
async def undo_revision(
    background: BackgroundTasks,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
    claude: Claude | None = Depends(optional_claude),
) -> MyBookResponse:
    """Take back the last applied revision (`can_undo`), until the next one is applied."""
    undone = await service.undo_revision(database, user)
    background.add_task(refresh_search_concepts, database, claude, user["_id"])
    return undone


@router.post("/sparks", response_model=SparkResponse)
async def add_spark(
    data: SparkRequest,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
) -> SparkResponse:
    """ "I have one like this" on a chapter of someone else's book. Private: its author never knows."""
    return await service.add_spark(database, user, data.book_id, data.chapter_id)


@router.get("/sparks", response_model=list[SparkResponse])
async def list_sparks(
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
) -> list[SparkResponse]:
    """The member's own sparks waiting for their next round."""
    return await service.list_sparks(database, user)


@router.delete("/sparks/{spark_id}", status_code=204)
async def remove_spark(
    spark_id: str,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
) -> None:
    await service.remove_spark(database, user, spark_id)


@router.get("/reading-questions", response_model=list[ReadingQuestionResponse])
async def list_reading_questions(
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
) -> list[ReadingQuestionResponse]:
    """The question waiting after a reading, if there is one."""
    return await service.list_reading_questions(database, user)


@router.post(
    "/reading-questions/{question_id}/answer",
    response_model=InterviewResponse,
    responses=STALE_QUESTION_RESPONSES,
)
async def answer_reading_question(
    question_id: str,
    data: ReadingAnswerRequest,
    background: BackgroundTasks,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
    claude: Claude | None = Depends(optional_claude),
) -> InterviewResponse:
    """Answer it. From `done`, changes are written in the background (`revision_status`). During a
    round it joins the round. While changes are waiting, it runs after the member decides."""
    try:
        return interview_view(
            await service.answer_reading_question(
                database, claude, user, question_id, data.answer, background
            )
        )
    except service.StaleQuestion as error:
        return stale_question(error)


@router.post("/reading-questions/{question_id}/dismiss", status_code=204)
async def dismiss_reading_question(
    question_id: str,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
) -> None:
    """Dismiss it, as quietly as a skip: never shown, never counted."""
    await service.dismiss_reading_question(database, user, question_id)
