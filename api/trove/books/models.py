from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from trove.core.models import NonEmptyText, RequestBody
from trove.interview.engine import MAX_BLURB, old_chapter_shape

# Books are plain white for now; the style is stored so covers can differ later without a migration.
CoverStyle = Literal["cover-1", "cover-2", "cover-3", "cover-4", "cover-5", "cover-6", "cover-7", "cover-8"]
BookStatus = Literal["draft", "on_shelf", "off_shelf"]
# The cover designs a member can choose on My book: "<kind>/<key>", one per approved art in web/src/ui/art/*/manifest.json
# (tests/test_book_editing.py checks the two lists match). A book without one gets its art from a hash of its id.
Design = Literal[
    "strata/lake",
    "strata/desert",
    "strata/coast",
    "strata/valley",
    "strata/karst",
    "strata/winter",
    "strata/fields",
    "strata/lagoon",
    "strata/city",
    "strata/forest",
    "watercolor/mesa",
    "watercolor/hills",
    "watercolor/lake",
    "watercolor/winter",
    "watercolor/city",
    "watercolor/blossom",
    "watercolor/autumn",
    "watercolor/beach",
    "watercolor/lighthouse-day",
    "watercolor/lighthouse-dusk",
]
# The AI's chapter text and blurbs have these limits too. Titles have none in the prompts, so these
# leave room (docs/review/decisions.md, row 30).
MAX_BOOK_TITLE = 80
MAX_CHAPTER_TITLE = 100
# The Librarian writes 3 to 5 sentences and keeps under MAX_TEXT; this leaves the member some room past that.
MAX_CHAPTER_TEXT = 1200
DEFAULT_COPIES = 3


class Chapter(BaseModel):
    id: str
    title: str
    # 3 to 5 sentences in the author's voice, one paragraph: a short preview of what the call is about.
    text: str

    @model_validator(mode="before")
    @classmethod
    def _old_shape(cls, data):
        return old_chapter_shape(data)


class AuthorChapter(Chapter):
    # The member's own interview words this chapter is grounded in. Only the author sees them.
    quotes: list[str]


class BookCard(BaseModel):
    """A book as it appears on the shelf."""

    id: str
    title: str
    author_name: str
    cover_style: CoverStyle
    # The cover design the author chose; null means the art comes from the book's id.
    design: Design | None = None
    blurb: str | None


class PublicBookResponse(BookCard):
    """A book as readers see it: the author's full name, but no contacts, copy counts or grounding quotes."""

    chapters: list[Chapter]


class ShelfPage(BaseModel):
    books: list[BookCard]
    # Pass as `after` to get the next page; null on the last page.
    next: str | None


class MyBookResponse(BaseModel):
    """The signed-in member's own book, as its author sees it."""

    id: str
    title: str
    author_name: str
    cover_style: CoverStyle
    design: Design | None = None
    blurb: str | None
    chapters: list[AuthorChapter]
    copies: int
    status: BookStatus
    published_at: datetime | None
    created_at: datetime
    updated_at: datetime
    # The last applied revision can be taken back now (POST /interview/book/undo). False while questions
    # or changes are open on the book, even if a revision is there to undo.
    can_undo: bool = False
    # When the last revision was applied, for "Your book was updated on Nov 9." Null once undone.
    revised_at: datetime | None = None


class BookEdit(RequestBody):
    """The member's own words for their book's title or back cover (plain text), or its cover design."""

    title: NonEmptyText | None = Field(None, max_length=MAX_BOOK_TITLE)
    blurb: NonEmptyText | None = Field(None, max_length=MAX_BLURB)
    design: Design | None = None

    @model_validator(mode="after")
    def something_to_change(self):
        if self.title is None and self.blurb is None and self.design is None:
            raise ValueError("Send a title, a blurb or a design to change.")
        return self


class ChapterEdit(RequestBody):
    """The member's own words for a chapter's title or text. Its quotes stay as they are."""

    title: NonEmptyText | None = Field(None, max_length=MAX_CHAPTER_TITLE)
    # Once the member saves their own text, a change of title never writes over it.
    text: NonEmptyText | None = Field(None, max_length=MAX_CHAPTER_TEXT)

    @model_validator(mode="after")
    def something_to_change(self):
        if self.title is None and self.text is None:
            raise ValueError("Send a title or a text to change.")
        return self
