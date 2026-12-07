from fastapi import APIRouter, Depends, Query, Request
from pymongo.asynchronous.database import AsyncDatabase

from trove.ai.client import optional_claude
from trove.auth.service import get_current_user, get_reader
from trove.core.database import get_database
from trove.discovery.models import LibrarianRecommendation, LibrariansPick, SearchResponse
from trove.discovery.service import librarian_recommendation, librarians_pick, search_books

router = APIRouter(prefix="/discovery", tags=["Discovery"])


@router.get("/search", response_model=SearchResponse)
async def search(
    q: str = Query("", max_length=100),
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
) -> SearchResponse:
    """Available books matching public story text or the author's full name."""
    return await search_books(database, q)


@router.get("/recommendation", response_model=LibrarianRecommendation)
async def recommendation(
    request: Request,
    user: dict = Depends(get_current_user),
    database: AsyncDatabase = Depends(get_database),
) -> LibrarianRecommendation:
    """The Librarian's one current pick, based only on this member's own book."""
    return await librarian_recommendation(database, user["_id"], optional_claude(request))


@router.get("/pick", response_model=LibrariansPick)
async def pick(
    user: dict | None = Depends(get_reader),
    database: AsyncDatabase = Depends(get_database),
) -> LibrariansPick:
    """The library's general pick: one book from the shelf for everyone without a book on it (visitors too), the
    same all week, with a quote from its own chapters. Never the signed-in reader's own book: its author gets the
    week's runner-up. Chosen without AI. Open to visitors (rate-limited by address)."""
    return await librarians_pick(database, reader_id=user["_id"] if user else None)
