"""Tag every book on the shelf for the Librarian's catalogue (docs/design/tagging.md). Safe to run again.

    python3 scripts/tag_books.py --samples         # the sample shelf, printed; no database, no writes
    python3 scripts/tag_books.py                   # dry run on your dev database: tags and prints, writes nothing
    python3 scripts/tag_books.py --write           # your dev database (MONGODB_DATABASE), saved to `catalogue`
    python3 scripts/tag_books.py --write --missing # only the books with no tags yet (after a run that stopped)
    python3 scripts/tag_books.py --live --write    # trove_prod, at release only

It makes one real Claude call per book (about 1.5 cents; the budget guard applies) unless AI_MODE=scripted.
Every book on the shelf is tagged, including one whose copies are all out. With --write each book is saved as
soon as its call comes back, so a run that stops part-way keeps what it did, and --missing picks up the rest.
"""

import asyncio
import sys
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime

from fastapi import HTTPException

from trove.ai.client import get_claude
from trove.books.samples import sample_documents
from trove.books.service import all_shelved_books
from trove.core.config import get_settings
from trove.core.database import connect
from trove.discovery import tagging

# The first book writes the cached vocabulary; the rest read it, a few at a time.
CONCURRENT_BOOKS = 4


async def _tag(
    claude, books: list[dict], done: Callable[[dict, tagging.Tagged], Awaitable[None]] | None = None
) -> list[tagging.Tagged]:
    limit = asyncio.Semaphore(CONCURRENT_BOOKS)

    async def one(book):
        async with limit:
            result = await tagging.tag_book(claude, book)
            if done is not None:
                await done(book, result)
            return result

    first = [await one(books[0])] if books else []
    return first + list(await asyncio.gather(*(one(book) for book in books[1:])))


def _report(books: list[dict], results: list[tagging.Tagged]) -> None:
    dropped: dict[str, int] = {}
    for book, result in zip(books, results, strict=True):
        if result.failed:
            print(f"- {book['title']}: the call failed; not tagged")
            continue
        tags = tagging.book_tags(result.chapters)
        print(f"- {book['title']}: {', '.join(tags['moment'])} | {', '.join(tags['world'])}")
        for reason, count in result.dropped.reasons.items():
            dropped[reason] = dropped.get(reason, 0) + count
    tagged = {b["_id"]: r.chapters for b, r in zip(books, results, strict=True) if not r.failed}
    titles = {b["_id"]: b["title"] for b in books}
    print("\nShelves:")
    for shelf in tagging.shelves(tagged):
        state = "" if shelf["shown"] else ", hidden"
        print(
            f"- {shelf['name']} ({len(shelf['book_ids'])}{state}): {', '.join(titles[b] for b in shelf['book_ids'])}"
        )
    print(f"\nDropped by the checks: {dict(sorted(dropped.items())) or 'nothing'}")


def _claude():
    try:
        return tagging.on_tagging_model(get_claude())
    except HTTPException as error:
        print(error.detail, file=sys.stderr)
        return None


async def main(argv: list[str]) -> int:
    if "--samples" in argv:
        if not (claude := _claude()):
            return 1
        books = sample_documents(datetime.now(UTC))
        _report(books, await _tag(claude, books))
        return 0
    settings = get_settings()
    live, write, missing = "--live" in argv, "--write" in argv, "--missing" in argv
    if not settings.mongodb_uri:
        print("Set MONGODB_URI in .env first.", file=sys.stderr)
        return 1
    if (settings.mongodb_database == "trove_prod") != live:
        print("The live database needs --live, and --live works only on trove_prod.", file=sys.stderr)
        return 1
    if not (claude := _claude()):
        return 1
    client = connect(settings.mongodb_uri)
    try:
        database = client[settings.mongodb_database]
        books = await all_shelved_books(database)
        if missing:
            tagged = set(await database.catalogue.distinct("book_id"))
            books = [book for book in books if book["_id"] not in tagged]
        model = getattr(claude, "model", tagging.TAGGING_MODEL)
        saved = 0

        async def save(book: dict, result: tagging.Tagged) -> None:
            nonlocal saved
            if write and not result.failed:
                await tagging.save_catalogue(
                    database, book, tagging.catalogue_documents(book, result.chapters, model=model)
                )
                saved += 1

        results = await _tag(claude, books, save)
        _report(books, results)
        verb = "Saved" if write else "Would save (dry run; --write saves)"
        count = saved if write else len(books)
        print(f"\n{settings.mongodb_database}: {verb} tags for {count} book{'' if count == 1 else 's'}.")
    finally:
        await client.close()
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1:])))
