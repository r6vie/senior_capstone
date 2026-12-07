from typing import Literal

from pydantic import BaseModel

from trove.books.models import BookCard

RecommendationState = Literal[
    "create_book",
    "continue_interview",
    "finish_book",
    "recommendation",
    "empty_shelf",
    "unavailable",
]


class LibrarianRecommendation(BaseModel):
    """What the shelf's Librarian cover shows for this signed-in member."""

    state: RecommendationState
    book: BookCard | None = None
    reason: str | None = None


class LibrariansPick(BaseModel):
    """The library's general pick for everyone without a book on the shelf: one book for the ISO week, with a
    quote from its own chapter text, fixed for the week. All null when the shelf is empty."""

    book: BookCard | None = None
    # One sentence (or the opening words) of the book's own chapter text, and the title of its chapter.
    quote: str | None = None
    chapter_title: str | None = None


class SearchResult(BaseModel):
    book: BookCard
    excerpt: str


class SearchResponse(BaseModel):
    results: list[SearchResult]
