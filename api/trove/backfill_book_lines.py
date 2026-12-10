"""Give the books written before the new book page what it needs (docs/design/system.md, "Build handoff: the book"):
a contents line under each chapter and Ask me about topics, from each book's own words (books/lines.py). A summary over
300 characters or a title over 60 is shortened, in the book's own words (Josef, 2026-12-09: "Yes, AI shortens"), and an
unclaimed or sample book's topics are fitted to four short ones. Safe to run again: it only fills what is missing or
too long.

    python3 scripts/backfill_book_lines.py                  # dry run on your dev database: writes nothing
    python3 scripts/backfill_book_lines.py --write          # your dev database (MONGODB_DATABASE)
    python3 scripts/backfill_book_lines.py --live --write   # trove_prod, at release only

The dry run lists what each book needs, and shows each summary and title that would be shortened, before -> after, so
they can be read before anything is written: those few cost one Haiku call each. With --write each book costs one Haiku
call (well under a cent; the budget guard applies) unless AI_MODE=scripted, and is saved as soon as its call comes
back, so a run that stops part-way keeps what it did. --write writes its own new shortening, which may differ a
little from the dry run's.
"""

import asyncio
import sys
from dataclasses import dataclass

from fastapi import HTTPException

from trove.ai.client import get_claude
from trove.books import lines
from trove.books.models import MAX_TOPIC, MAX_TOPICS, can_be_checked_out
from trove.core.config import get_settings
from trove.core.database import connect
from trove.interview.engine import MAX_BLURB, MAX_BOOK_TITLE

CONCURRENT_BOOKS = 4


@dataclass
class Needs:
    lines: list[str]
    topics: bool
    summary: bool
    title: bool

    def any(self) -> bool:
        return bool(self.lines) or self.topics or self.summary or self.title

    def describe(self) -> str:
        parts = [f"{len(self.lines)} lines"] if self.lines else []
        return ", ".join(parts + [name for name in ("topics", "summary", "title") if getattr(self, name)])


def needs_of(book: dict) -> Needs:
    """What `book` is missing. A member's topics are written only if they never had any: [] is their choice."""
    ours = not can_be_checked_out(book)  # unclaimed or sample: no member's own words to keep
    topics = book.get("ask_me_about")
    return Needs(
        lines=[c["id"] for c in book["chapters"] if not c.get("contents_line")],
        topics=topics is None
        or (ours and (len(topics) > MAX_TOPICS or any(len(topic) > MAX_TOPIC for topic in topics))),
        summary=len(book.get("blurb") or "") > MAX_BLURB,
        title=len(book["title"]) > MAX_BOOK_TITLE,
    )


async def backfill(database, claude, book: dict, needs: Needs) -> lines.Fit:
    found = await lines.fit(
        claude, book, lines=needs.lines, topics=needs.topics, summary=needs.summary, title=needs.title
    )
    await lines.save_lines(database, book, found.lines)
    if found.topics:
        # Only over the topics it read (none, for most): a member's own edit meanwhile stays.
        await database.books.update_one(
            {"_id": book["_id"], "ask_me_about": book.get("ask_me_about")},
            {"$set": {"ask_me_about": found.topics}},
        )
    changes: dict = {}
    if found.summary:
        changes["blurb"] = found.summary
    if found.title:
        changes["title"] = found.title
    if changes:
        # Only if the words it was fitted from are still there.
        await database.books.update_one(
            {"_id": book["_id"], "title": book["title"], "blurb": book.get("blurb")}, {"$set": changes}
        )
    return found


async def preview(claude, shortened: list[tuple[dict, Needs]]) -> float:
    """Each summary and title that would be shortened, before -> after. Writes nothing."""
    limit = asyncio.Semaphore(CONCURRENT_BOOKS)

    async def one(book: dict, needs: Needs) -> tuple[dict, Needs, lines.Fit | None]:
        async with limit:
            try:
                return book, needs, await lines.fit(claude, book, summary=needs.summary, title=needs.title)
            except Exception:  # shown as not shortened
                return book, needs, None

    spent = 0.0
    print("\nShortened (dry run):")
    for book, needs, found in await asyncio.gather(*(one(book, needs) for book, needs in shortened)):
        spent += found.cost if found else 0.0
        whose = "unclaimed" if book.get("unclaimed") else "sample" if book.get("is_sample") else "member"
        print(f"\n## {book['title']} ({whose})")
        for name, wanted, before, after in (
            ("Title", needs.title, book["title"], found and found.title),
            ("Summary", needs.summary, book.get("blurb"), found and found.summary),
        ):
            if wanted:
                print(f"{name}, before ({len(before)}): {before}")
                print(
                    f"{name}, after ({len(after)}): {after}"
                    if after
                    else f"{name}: couldn't shorten it in its own words; left as it is"
                )
    return spent


async def main(argv: list[str]) -> int:
    settings = get_settings()
    live, write = "--live" in argv, "--write" in argv
    if not settings.mongodb_uri:
        print("Set MONGODB_URI in .env first.", file=sys.stderr)
        return 1
    if (settings.mongodb_database == "trove_prod") != live:
        print("The live database needs --live, and --live works only on trove_prod.", file=sys.stderr)
        return 1
    client = connect(settings.mongodb_uri)
    try:
        database = client[settings.mongodb_database]
        books = [book async for book in database.books.find({})]
        todo = [(book, needs) for book in books if (needs := needs_of(book)).any()]
        for book, needs in todo:
            print(f"- {book['title']}: {needs.describe()}")
        shortened = [(book, needs) for book, needs in todo if needs.summary or needs.title]
        if not todo or (not write and not shortened):
            print(
                f"\n{settings.mongodb_database}: {len(todo)} of {len(books)} books need something (dry run)."
            )
            return 0
        try:
            claude = get_claude()
        except HTTPException as error:
            print(error.detail, file=sys.stderr)
            return 1
        if not write:
            spent = await preview(claude, shortened)
            print(
                f"\n{settings.mongodb_database}: {len(todo)} of {len(books)} books need something; {len(shortened)}"
                f" shortened above for ${spent:.3f} (dry run: nothing written)."
            )
            return 0
        limit = asyncio.Semaphore(CONCURRENT_BOOKS)
        spent, failed = 0.0, []

        async def one(book: dict, needs: Needs) -> None:
            nonlocal spent
            async with limit:
                try:
                    found = await backfill(database, claude, book, needs)
                except Exception as error:  # one book failing shouldn't stop the rest
                    failed.append(f"{book['title']}: {type(error).__name__}")
                    return
                spent += found.cost
                missed = len(needs.lines) - len(found.lines)
                if missed:
                    failed.append(f"{book['title']}: {missed} lines didn't pass the checks")

        await asyncio.gather(*(one(book, needs) for book, needs in todo))
        print(f"\n{settings.mongodb_database}: backfilled {len(todo)} books for ${spent:.3f}.")
        for line in failed:
            print(f"- {line}")
    finally:
        await client.close()
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1:])))
