from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Response, status
from pymongo.asynchronous.database import AsyncDatabase

from trove.ai.client import Claude, optional_claude
from trove.auth.service import get_current_user, get_reader
from trove.books import bookmarks, lines
from trove.books import service as books
from trove.books.models import (
    BookCard,
    BookEdit,
    BookmarksResponse,
    ChapterEdit,
    MyBookResponse,
    MyBookState,
    PartnerShelf,
    PartnerShelves,
    PublicBookResponse,
    ShelfPage,
)
from trove.books.service import get_book_of, get_public_book, list_shelf, my_book_view, shelf_cursor
from trove.core.database import get_database
from trove.discovery.service import refresh_search_concepts
from trove.interview.service import changes_waiting, nothing_open

router = APIRouter(prefix="/books", tags=["Books"])


def _card(book: dict) -> dict:
    return {**book, "id": book["_id"], "blurb": book.get("blurb")}


@router.get("", response_model=ShelfPage)
async def shelf(
    limit: int = Query(20, ge=1, le=50),
    after: str | None = Query(None, max_length=200, description="The `next` value from the previous page."),
    user: dict | None = Depends(get_reader),
    database: AsyncDatabase = Depends(get_database),
) -> ShelfPage:
    """Books on the shelf, newest first. Open to visitors without an account (rate-limited by address)."""
    # Ask for one extra book to know whether there is another page.
    try:
        books = await list_shelf(database, limit=limit + 1, after=after, cards_only=True)
    except ValueError:
        raise HTTPException(status_code=422, detail="This shelf position is not valid.") from None
    page = books[:limit]
    return ShelfPage(
        books=[BookCard.model_validate(_card(book)) for book in page],
        next=shelf_cursor(page[-1]) if len(books) > limit else None,
    )


@router.get("/partner-shelves", response_model=PartnerShelves)
async def partner_shelves(
    user: dict | None = Depends(get_reader),
    database: AsyncDatabase = Depends(get_database),
) -> PartnerShelves:
    """The partner shelves that have books (partners.py), each with its title and books, newest first. Open to
    visitors, like the shelf."""
    return PartnerShelves(
        shelves=[
            PartnerShelf(
                key=shelf["key"],
                title=shelf["title"],
                books=[BookCard.model_validate(_card(book)) for book in shelf["books"]],
            )
            for shelf in await books.partner_shelves(database)
        ]
    )


@router.get("/me", response_model=MyBookResponse | None)
async def my_book(
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
) -> MyBookResponse | None:
    """The member's own book, or null before they have one: an answer, not an error, since the shelf
    asks on every visit."""
    book = await get_book_of(database, user["_id"])
    if book is None:
        return None
    return my_book_view(book, undoable=await nothing_open(database, user["_id"]))


@router.get("/me/state", response_model=MyBookState)
async def my_book_state(
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
) -> MyBookState:
    """Where the member is with their own book, for the shelf's block: none, in_progress, drafted, shelved
    or taken_down."""
    return MyBookState(state=await books.book_state_of(database, user["_id"]))


async def _own_view(database: AsyncDatabase, book: dict | None, user_id: str) -> MyBookResponse:
    return my_book_view(book, undoable=await nothing_open(database, user_id))


async def _editable(database: AsyncDatabase, user_id: str) -> None:
    # The member decides on waiting changes first, so an edit and a proposal never collide.
    if await changes_waiting(database, user_id):
        raise HTTPException(
            status_code=409, detail="You have proposed changes waiting. Decide on those first, then edit."
        )


@router.patch("/me", response_model=MyBookResponse)
async def edit_my_book(
    data: BookEdit,
    background: BackgroundTasks,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
    claude: Claude | None = Depends(optional_claude),
) -> MyBookResponse:
    """Change the book's title, summary (`blurb`) or Ask me about topics, in the member's own words, or its cover
    design. On a published book it's live at once, and POST /interview/book/undo takes back the title and summary.
    409 while proposed changes wait, except for the design and topics, which no proposal touches."""
    if data.title is not None or data.blurb is not None:
        await _editable(database, user["_id"])
    try:
        book = await books.edit_book(
            database,
            user["_id"],
            title=data.title,
            blurb=data.blurb,
            design=data.design,
            ask_me_about=data.ask_me_about,
        )
    except books.EditRefused as error:
        raise HTTPException(status_code=error.status_code, detail=error.detail) from None
    # Search concepts follow the words (discovery/concepts.py).
    background.add_task(refresh_search_concepts, database, claude, user["_id"])
    return await _own_view(database, book, user["_id"])


@router.patch("/me/chapters/{chapter_id}", response_model=MyBookResponse)
async def edit_my_chapter(
    chapter_id: str,
    data: ChapterEdit,
    background: BackgroundTasks,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
    claude: Claude | None = Depends(optional_claude),
) -> MyBookResponse:
    """Change a chapter's title or text. Its quotes stay. Text the member saves is theirs: a change of
    title never writes over it. A new text gets a new contents line a moment later, in the background."""
    await _editable(database, user["_id"])
    try:
        book = await books.edit_chapter(database, user["_id"], chapter_id, title=data.title, text=data.text)
    except books.EditRefused as error:
        raise HTTPException(status_code=error.status_code, detail=error.detail) from None
    background.add_task(refresh_search_concepts, database, claude, user["_id"])
    if data.text is not None:
        background.add_task(lines.refresh, database, claude, book["_id"], [chapter_id])
    return await _own_view(database, book, user["_id"])


@router.post("/me/take-down", response_model=MyBookResponse)
async def take_down(
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
) -> MyBookResponse:
    """Take the book off the shelf. No new checkouts; anything already arranged goes ahead."""
    book = await books.take_off_shelf(database, user["_id"])
    if book is None:
        raise HTTPException(status_code=409, detail="Your book isn\u2019t on the shelf.")
    return await _own_view(database, book, user["_id"])


@router.post("/me/put-back", response_model=MyBookResponse)
async def put_back(
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
) -> MyBookResponse:
    """Put a book that was taken down back on the shelf, in the same place as before."""
    book = await books.put_back_on_shelf(database, user["_id"])
    if book is None:
        raise HTTPException(status_code=409, detail="Your book isn\u2019t off the shelf.")
    return await _own_view(database, book, user["_id"])


@router.get("/bookmarks", response_model=BookmarksResponse)
async def my_bookmarks(
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
) -> BookmarksResponse:
    """The member's bookmarked books that are on the shelf, newest bookmark first. Private to them."""
    cards = await books.shelf_cards(database, await bookmarks.bookmarked_ids(database, user["_id"]))
    return BookmarksResponse(books=[BookCard.model_validate(_card(book)) for book in cards])


@router.put("/{book_id}/bookmark", status_code=status.HTTP_204_NO_CONTENT)
async def bookmark_book(
    book_id: str,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
) -> Response:
    """Bookmark a book on the shelf (unclaimed and sample books too). Not one's own book. Safe to repeat."""
    book = await get_public_book(database, book_id)
    if book is None:
        raise HTTPException(status_code=404, detail="This book isn\u2019t on the shelf.")
    if book["author_id"] == user["_id"]:
        raise HTTPException(status_code=422, detail="Your own book can\u2019t be bookmarked.")
    await bookmarks.bookmark(database, user["_id"], book_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/{book_id}/bookmark", status_code=status.HTTP_204_NO_CONTENT)
async def unbookmark_book(
    book_id: str,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
) -> Response:
    """Remove a bookmark, whether or not the book is still on the shelf. Safe to repeat."""
    await bookmarks.unbookmark(database, user["_id"], book_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{book_id}/cover.png", response_class=Response, include_in_schema=False)
async def cover_picture(
    book_id: str,
    v: str | None = Query(None, max_length=40),
    database: AsyncDatabase = Depends(get_database),
) -> Response:
    """The book's lettered cover as a PNG at 2x, for email (covers.py). Public, like the shelf. Asked for at its
    current version it is cached for good; the address changes when the cover does."""
    found = await books.cover_picture(database, book_id)
    if found is None:
        raise HTTPException(status_code=404, detail="No such cover.")
    picture, version = found
    cache = "public, max-age=31536000, immutable" if v == version else "public, max-age=3600"
    return Response(picture, media_type="image/png", headers={"Cache-Control": cache})


@router.get("/{book_id}", response_model=PublicBookResponse)
async def open_book(
    book_id: str,
    user: dict | None = Depends(get_reader),
    database: AsyncDatabase = Depends(get_database),
) -> PublicBookResponse:
    """A book on the shelf: the author's full name, the back cover and the chapters. Open to visitors."""
    book = await get_public_book(database, book_id)
    if book is None:
        raise HTTPException(status_code=404, detail="This book isn\u2019t on the shelf.")
    marked = user is not None and await bookmarks.is_bookmarked(database, user["_id"], book_id)
    return PublicBookResponse.model_validate({**_card(book), "bookmarked": marked})
