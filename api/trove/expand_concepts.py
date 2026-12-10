"""Write search concepts for every book on the shelf that needs them (discovery/concepts.py). Safe to run again:
a book is expanded only when it has none yet, a chapter changed since, or the prompt is newer.

    python3 scripts/expand_concepts.py                   # your dev database, dry run: lists what it would expand
    python3 scripts/expand_concepts.py --write           # your dev database (MONGODB_DATABASE), saved
    python3 scripts/expand_concepts.py --write --all     # every book again, stale or not
    python3 scripts/expand_concepts.py --live --write    # trove_prod, at release only

One Haiku call per book expanded (about a tenth of a cent; the budget guard applies) unless AI_MODE=scripted.
"""

import asyncio
import sys

from fastapi import HTTPException

from trove.ai.client import get_claude
from trove.books.service import all_shelved_books
from trove.core.config import get_settings
from trove.core.database import connect
from trove.discovery import concepts

CONCURRENT_BOOKS = 6


async def expand(database, claude, books: list[dict]) -> tuple[int, int]:
    """Expand and save each book given, a few at a time. Returns (saved, failed)."""
    limit = asyncio.Semaphore(CONCURRENT_BOOKS)
    model = getattr(claude, "model", concepts.CONCEPTS_MODEL)
    saved = failed = 0

    async def one(book):
        nonlocal saved, failed
        async with limit:
            found = await concepts.expand_book(claude, book)
        if found is None:
            failed += 1
            print(f"- {book['title']}: the call failed; run this again later")
            return
        await concepts.save(database, concepts.document(book, found, model=model))
        saved += 1

    await asyncio.gather(*(one(book) for book in books))
    return saved, failed


async def main(argv: list[str]) -> int:
    settings = get_settings()
    live, write, everything = "--live" in argv, "--write" in argv, "--all" in argv
    if not settings.mongodb_uri:
        print("Set MONGODB_URI in .env first.", file=sys.stderr)
        return 1
    if (settings.mongodb_database == "trove_prod") != live:
        print("The live database needs --live, and --live works only on trove_prod.", file=sys.stderr)
        return 1
    client = connect(settings.mongodb_uri)
    try:
        database = client[settings.mongodb_database]
        books = await all_shelved_books(database)
        stored = {
            s["_id"]: s
            async for s in database.search_concepts.find({"_id": {"$in": [b["_id"] for b in books]}})
        }
        todo = [b for b in books if everything or concepts.stale(stored.get(b["_id"]), b)]
        print(f"{settings.mongodb_database}: {len(todo)} of {len(books)} books need search concepts.")
        if not write:
            for book in todo:
                print(f"- {book['title']}")
            print("Dry run: nothing written. Add --write to expand them.")
            return 0
        try:
            claude = concepts.on_concepts_model(get_claude())
        except HTTPException as error:
            print(error.detail, file=sys.stderr)
            return 1
        saved, failed = await expand(database, claude, todo)
        print(f"Saved search concepts for {saved} books; {failed} failed.")
        return 1 if failed else 0
    finally:
        await client.close()


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1:])))
