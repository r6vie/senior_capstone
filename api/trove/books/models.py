from datetime import datetime
from typing import Annotated, Literal, get_args

from pydantic import BaseModel, BeforeValidator, Field, model_validator

from trove.core.models import NonEmptyText, RequestBody, SingleLineText
from trove.interview.engine import MAX_BLURB, MAX_BOOK_TITLE, MAX_CHAPTER_TITLE, old_chapter_shape

# Books are plain white for now; the style is stored so covers can differ later without a migration.
CoverStyle = Literal["cover-1", "cover-2", "cover-3", "cover-4", "cover-5", "cover-6", "cover-7", "cover-8"]
BookStatus = Literal["draft", "on_shelf", "off_shelf"]
# The cover designs a member can choose on My book: "watercolor/<key>", one per approved art in
# web/src/ui/art/watercolor/manifest.json, watercolor set 3 (Josef, 2026-12-07; tests/test_book_editing.py checks the
# two lists match). A book without one gets its art from a hash of its id.
Design = Literal[
    "watercolor/mesa",
    "watercolor/hills",
    "watercolor/lake",
    "watercolor/winter",
    "watercolor/city",
    "watercolor/blossom",
    "watercolor/autumn",
    "watercolor/beach",
    "watercolor/lighthouse-day",
    "watercolor/prairie",
    "watercolor/lighthouse-dusk",
    "watercolor/umbrellas",
    "watercolor/cranes",
    "watercolor/bloom",
    "watercolor/tulip",
    "watercolor/rain",
    "watercolor/flock",
    "watercolor/thread",
    "watercolor/fold",
    "watercolor/ripple",
    "watercolor/boat",
    "watercolor/ink",
    "watercolor/stars",
    "watercolor/sprouts",
    "watercolor/contour",
    "watercolor/mountain-lake",
    "watercolor/desert-arch",
    "watercolor/sea-cliffs",
    "watercolor/autumn-hills",
    "watercolor/karst",
    "watercolor/aurora",
    "watercolor/long-fields",
    "watercolor/lagoon",
    "watercolor/lakefront",
    "watercolor/forest",
    "watercolor/cappadocia",
    "watercolor/drift",
    "watercolor/beneath",
    "watercolor/sunflowers",
    "watercolor/koi",
]
# Set 2 replaced the strata designs, each with its watercolour repainting (`strataToWatercolor` in the manifest), so a
# member who chose one keeps the same picture. trove/migrate_designs.py rewrites the stored values once.
STRATA_TO_WATERCOLOR: dict[str, str] = {
    "strata/lake": "watercolor/mountain-lake",
    "strata/desert": "watercolor/desert-arch",
    "strata/coast": "watercolor/sea-cliffs",
    "strata/valley": "watercolor/autumn-hills",
    "strata/karst": "watercolor/karst",
    "strata/winter": "watercolor/aurora",
    "strata/fields": "watercolor/long-fields",
    "strata/lagoon": "watercolor/lagoon",
    "strata/city": "watercolor/lakefront",
    "strata/forest": "watercolor/forest",
}
DESIGNS = frozenset(get_args(Design))


def current_design(value: object) -> object:
    """A stored design as it reads now: a strata design as its repainting, and one no longer offered as none, so a
    book stored before the migration still reads."""
    if isinstance(value, str) and value not in DESIGNS:
        return STRATA_TO_WATERCOLOR.get(value)
    return value


# A design read back from the database.
StoredDesign = Annotated[Design | None, BeforeValidator(current_design)]
# The Ask me about topics on the author's plate: up to four chips, each a few words (books/lines.py writes them).
# Up to three topics, each fitting one chip on the author plate (Josef, 2026-12-09: 3 of 24, down from 4 of 40).
MAX_TOPICS, MAX_TOPIC = 3, 24
# The Librarian writes 3 to 5 sentences and keeps under MAX_TEXT; this leaves the member some room past that.
MAX_CHAPTER_TEXT = 1200
DEFAULT_COPIES = 3


class Chapter(BaseModel):
    id: str
    title: str
    # 3 to 5 sentences in the author's voice, one paragraph: a short preview of what the call is about.
    text: str
    # One line under its title on the contents page (at most 90 characters, serif italic), written from its text
    # (books/lines.py) and refreshed when the text changes. Null until written. Not `summary`: chapters saved before
    # 2026-12-05 used that name for their text, and migrations.py would read one as the old shape.
    contents_line: str | None = None

    @model_validator(mode="before")
    @classmethod
    def _old_shape(cls, data):
        return old_chapter_shape(data)


class AuthorChapter(Chapter):
    # The member's own interview words this chapter is grounded in. Only the author sees them.
    quotes: list[str]


def can_be_checked_out(book: dict) -> bool:
    """Contract: whether anyone could check this book out. Unclaimed books (books/unclaimed.py) and sample books
    (books/samples.py) have no member behind them: they read like any book on the shelf and in search, but
    checking out, the card, the weekly pick and recommendations all skip them (Josef, 2026-12-07)."""
    return not (book.get("unclaimed") or book.get("is_sample"))


# can_be_checked_out as a query, so a list of books that can be checked out isn't crowded out by those that can't.
CAN_CHECK_OUT = {"unclaimed": {"$ne": True}, "is_sample": {"$ne": True}}


class BookCard(BaseModel):
    """A book as it appears on the shelf."""

    id: str
    title: str
    author_name: str
    cover_style: CoverStyle
    # The cover design the author chose; null means the art comes from the book's id.
    design: StoredDesign = None
    blurb: str | None
    # Made for someone who hasn't joined yet (books/unclaimed.py). It reads like any book but can't be checked out.
    unclaimed: bool = False
    # False for an unclaimed or a sample book (can_be_checked_out): disable Ask to check out on this one field.
    can_check_out: bool = True

    @model_validator(mode="before")
    @classmethod
    def _can_check_out(cls, data):
        if isinstance(data, dict) and "can_check_out" not in data:
            data = {**data, "can_check_out": can_be_checked_out(data)}
        return data


class SourcePart(BaseModel):
    """One source of an unclaimed book, for the one line under its plate: "Sources: [Weatherhead News](url), 2019 ·
    [Personal blog](url), 2020" (Josef, 2026-12-09). The page joins them; the name links to the url when there is one."""

    name: str
    url: str | None = None
    year: int | None = None


def first_topics(value: object) -> object:
    """At most three topics are shown, strongest first; a book from before the cap keeps its first three."""
    return value[:MAX_TOPICS] if isinstance(value, list) else []


Topics = Annotated[list[str], BeforeValidator(first_topics)]


class AuthorCwru(BaseModel):
    # Ready to print: "Computer Science · 2027", or the program or the year alone.
    line: str
    # The tick beside it. False for now: nothing verifies a program or year yet (auth.service.cwru_lines_of).
    verified: bool


class PublicBookResponse(BookCard):
    """A book as readers see it: the author's full name, but no contacts, copy counts or grounding quotes."""

    chapters: list[Chapter]
    # The author's Ask me about chips, in their words. Empty: the label is left out and the plate closes up.
    ask_me_about: Topics = []
    # The plate's CWRU line, from the author's account, or an unclaimed book's seed. Null when there's no program or
    # year: the line is left out.
    author_cwru: AuthorCwru | None = None
    # An unclaimed book only: its sources, at most two, the one it draws on most first, e.g. [{"name": "Weatherhead
    # News", "url": "https://…", "year": 2019}]. Shown as "Source: …" or "Sources: … · …". Null on every other book.
    source_note: list[SourcePart] | None = None
    # Whether the signed-in member has bookmarked it (always false for a visitor). Only they ever see it.
    bookmarked: bool = False


# Where a member is with their own book, for the shelf's block (docs/design/system.md, "Open browsing"):
# none (no interview yet), in_progress (interviewing), at_reveal (the interview is over and the book waits at the
# reveal for a title), drafted (written, not on the shelf yet), shelved, or
# taken_down (off the shelf by its author).
BookState = Literal["none", "in_progress", "at_reveal", "drafted", "shelved", "taken_down"]


class MyBookState(BaseModel):
    state: BookState


class BookmarksResponse(BaseModel):
    """The signed-in member's bookmarked books on the shelf, newest bookmark first."""

    books: list[BookCard]


class PartnerShelf(BaseModel):
    """A partner's shelf in the library (partners.py): its title and books, and nothing else about the partner."""

    key: str
    title: str
    books: list[BookCard]


class PartnerShelves(BaseModel):
    shelves: list[PartnerShelf]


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
    design: StoredDesign = None
    blurb: str | None
    chapters: list[AuthorChapter]
    ask_me_about: Topics = []
    author_cwru: AuthorCwru | None = None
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
    """The member's own words for their book's title, summary (`blurb`) or Ask me about topics (plain text), or its
    cover design. Topics are the whole list as it should be: [] clears them."""

    title: SingleLineText | None = Field(None, max_length=MAX_BOOK_TITLE)
    blurb: NonEmptyText | None = Field(None, max_length=MAX_BLURB)
    ask_me_about: list[Annotated[SingleLineText, Field(max_length=MAX_TOPIC)]] | None = Field(
        None, max_length=MAX_TOPICS
    )
    design: Design | None = None

    @model_validator(mode="after")
    def something_to_change(self):
        if self.title is None and self.blurb is None and self.design is None and self.ask_me_about is None:
            raise ValueError("Send a title, a summary, topics or a design to change.")
        return self


class ChapterEdit(RequestBody):
    """The member's own words for a chapter's title or text. Its quotes stay as they are."""

    title: SingleLineText | None = Field(None, max_length=MAX_CHAPTER_TITLE)
    # Once the member saves their own text, a change of title never writes over it.
    text: NonEmptyText | None = Field(None, max_length=MAX_CHAPTER_TEXT)

    @model_validator(mode="after")
    def something_to_change(self):
        if self.title is None and self.text is None:
            raise ValueError("Send a title or a text to change.")
        return self
