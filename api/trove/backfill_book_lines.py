"""Give the books written before the new book page what it needs (docs/design/system.md, "Build handoff: the book"):
a contents line under each chapter and Ask me about topics, from each book's own words (books/lines.py). Unclaimed
and sample books also get a summary cut to 300 characters and a title cut to 60 where theirs run longer, and their
topics fitted to four short ones. Safe to run again: it only fills what is missing or too long.

    python3 scripts/backfill_book_lines.py                  # dry run on your dev database: counts, no AI, no writes
    python3 scripts/backfill_book_lines.py --write          # your dev database (MONGODB_DATABASE)
    python3 scripts/backfill_book_lines.py --live --write   # trove_prod, at release only

A member's own long summary or title is left alone until Josef decides (2026-12-09); `--members-long` would cut those
too. With --write each book costs one Haiku call (well under a cent; the budget guard applies) unless AI_MODE=scripted,
and is saved as soon as its call comes back, so a run that stops part-way keeps what it did.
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


def needs_of(book: dict, *, members_long: bool = False) -> Needs:
    """What `book` is missing. A member's topics are written only if they never had any: [] is their choice."""
    ours = not can_be_checked_out(book)  # unclaimed or sample: no member's own words to keep
    topics = book.get("ask_me_about")
    return Needs(
        lines=[c["id"] for c in book["chapters"] if not c.get("contents_line")],
        topics=topics is None
        or (ours and (len(topics) > MAX_TOPICS or any(len(topic) > MAX_TOPIC for topic in topics))),
        summary=(ours or members_long) and len(book.get("blurb") or "") > MAX_BLURB,
        title=(ours or members_long) and len(book["title"]) > MAX_BOOK_TITLE,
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


async def main(argv: list[str]) -> int:
    settings = get_settings()
    live, write, members_long = "--live" in argv, "--write" in argv, "--members-long" in argv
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
        todo = [(book, needs) for book in books if (needs := needs_of(book, members_long=members_long)).any()]
        for book, needs in todo:
            print(f"- {book['title']}: {needs.describe()}")
        if not write:
            print(
                f"\n{settings.mongodb_database}: {len(todo)} of {len(books)} books need something (dry run)."
            )
            return 0
        try:
            claude = get_claude()
        except HTTPException as error:
            print(error.detail, file=sys.stderr)
            return 1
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
