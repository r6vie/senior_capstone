"""Seed books for people who haven't joined yet (books/unclaimed.py). Run it with `python3 scripts/seed_unclaimed.py`."""

import argparse
import asyncio
import sys
from pathlib import Path

from fastapi import HTTPException

from trove.books import unclaimed
from trove.books.service import ensure_indexes as ensure_book_indexes
from trove.books.unclaimed import plural
from trove.core.config import get_settings
from trove.core.database import connect


def _arguments(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="seed_unclaimed.py", description=__doc__)
    parser.add_argument("folder", nargs="?", type=Path, help="a folder of one .json file per person")
    parser.add_argument("--write", action="store_true", help="write; without it, print what would be written")
    parser.add_argument(
        "--remove",
        nargs="*",
        metavar="KEY",
        help="delete these people's books and claim records (their files' keys), or every one with --all",
    )
    parser.add_argument("--all", action="store_true", help="with --remove: every book this seeder added")
    parser.add_argument(
        "--unforget",
        nargs="+",
        metavar="KEY",
        help="let these people be seeded again after their book was removed or deleted (it stays gone otherwise)",
    )
    parser.add_argument(
        "--tag", action="store_true", help="with --write: tag the books for search (one AI call each)"
    )
    parser.add_argument(
        "--live", action="store_true", help="the live site: needs MONGODB_DATABASE=trove_prod"
    )
    arguments = parser.parse_args(argv)
    removing = arguments.remove is not None
    if arguments.unforget is not None:
        if removing or arguments.folder is not None or arguments.tag:
            parser.error("--unforget takes only keys (and --write)")
        return arguments
    if removing and arguments.folder is not None:
        parser.error("--remove takes keys, not a folder")
    if not removing and arguments.folder is None:
        parser.error("give the folder of people, or --remove KEY")
    if removing and bool(arguments.remove) == arguments.all:
        parser.error("--remove needs the keys to remove, or --all (not both)")
    if arguments.all and not removing:
        parser.error("--all goes with --remove")
    if arguments.tag and not arguments.write:
        parser.error("--tag needs --write")
    return arguments


def _database_allowed(settings, live: bool) -> str | None:
    """Why this database can't be seeded, or None. Like seed.py: dev databases by default, the live one by name."""
    if not settings.mongodb_uri:
        return "Set MONGODB_URI in .env first."
    if live:
        if settings.mongodb_database != "trove_prod":
            return "--live seeds only trove_prod: set MONGODB_DATABASE=trove_prod."
    elif not settings.mongodb_database.startswith("trove_dev"):
        return "Refusing to seed: MONGODB_DATABASE must start with trove_dev (or pass --live)."
    return None


async def _tag(database, books: list[dict]) -> int:
    """Tag the seeded books for search with the same pipeline as scripts/tag_books.py."""
    from trove.ai.client import get_claude
    from trove.books.service import get_public_book
    from trove.discovery import tagging

    try:
        claude = tagging.on_tagging_model(get_claude())
    except HTTPException as error:
        print(f"Not tagged: {error.detail}", file=sys.stderr)
        return 0
    model = getattr(claude, "model", tagging.TAGGING_MODEL)
    tagged = 0
    # In the shape readers see, as scripts/tag_books.py tags them: the grounding quotes stay out of the call.
    for book in [await get_public_book(database, book["_id"]) for book in books]:
        result = await tagging.tag_book(claude, book)
        if result.failed:
            print(f"- {book['title']}: the tagging call failed; run scripts/tag_books.py --write later")
            continue
        await tagging.save_catalogue(
            database, book, tagging.catalogue_documents(book, result.chapters, model=model)
        )
        tagged += 1
    # And the words a member might search with that the books don't use (scripts/expand_concepts.py).
    from trove.discovery import concepts
    from trove.expand_concepts import expand

    saved, _ = await expand(database, concepts.on_concepts_model(get_claude()), [b for b in books if b])
    print(f"Search concepts for {saved} of them.")
    return tagged


async def _remove(database, keys: list[str] | None, *, write: bool) -> int:
    """Remove some people's books (by key), or every seeded book when `keys` is None."""
    books = [
        book
        for book in await unclaimed.seeded_books(database)
        if keys is None or book["unclaimed_key"] in keys
    ]
    unknown = sorted(set(keys or []) - {book["unclaimed_key"] for book in books})
    for key in unknown:
        print(f"No unclaimed book has the key {key}.", file=sys.stderr)
    if unknown:
        print("Nothing removed.", file=sys.stderr)
        return 1
    for book in sorted(books, key=lambda book: book["unclaimed_key"]):
        print(f'remove {book["unclaimed_key"]}: {book["author_name"]}, "{book["title"]}"')
    if not write:
        print(
            f"\nDry run: nothing removed. Add --write to remove {plural(len(books), 'book')} and their claim records. "
            "They stay gone: a later seed skips them unless you --unforget them."
        )
        return 0
    removed = await unclaimed.remove_seeded(database, keys)
    print(f"\nRemoved {plural(len(removed), 'unclaimed book')} and their claim records.")
    return 0


async def _unforget(database, keys: list[str], *, write: bool) -> int:
    """Lift the tombstones of these people, so a later seed can add their books again."""
    stones = await unclaimed.tombstones.buried(database, [unclaimed.book_id_of(key) for key in keys])
    gone = {key for key in keys if unclaimed.book_id_of(key) in stones}
    unknown = sorted(set(keys) - gone)
    for key in unknown:
        print(f"{key} was never removed or deleted; nothing to unforget.", file=sys.stderr)
    if unknown:
        print("Nothing changed.", file=sys.stderr)
        return 1
    for key in sorted(gone):
        print(f"unforget {key}: the next seed with its file adds its book again")
    if not write:
        print(f"\nDry run: nothing changed. Add --write to unforget {len(gone)}.")
        return 0
    lifted = await unclaimed.unforget(database, sorted(gone))
    print(f"\nUnforgot {len(lifted)}. Their books come back only when you seed their files again.")
    return 0


async def run(database, arguments: argparse.Namespace) -> int:
    if getattr(arguments, "unforget", None) is not None:
        return await _unforget(database, arguments.unforget, write=arguments.write)
    if arguments.remove is not None:
        return await _remove(database, None if arguments.all else arguments.remove, write=arguments.write)

    loaded = unclaimed.load_folder(arguments.folder)
    problems = loaded.problems + (await unclaimed.check_against_database(database, loaded.people))
    if problems:
        print("Nothing written. Fix these first:", file=sys.stderr)
        for problem in problems:
            print(f"- {problem}", file=sys.stderr)
        return 1
    for line in await unclaimed.plan(database, loaded.people):
        print(line)
    # Neither stops the run: a namesake is possible, and a book without a file may be meant to stay.
    if warnings := await unclaimed.name_warnings(database, loaded.people):
        print("\nCheck these names: the same person may already be on Trove.")
        for warning in warnings:
            print(f"- {warning}")
    if gone := await unclaimed.without_files(database, loaded.people):
        print("\nOn the shelf from an earlier seed, with no file here (left as they are):")
        for line in gone:
            print(f"- {line}")
    if not arguments.write:
        count = len(loaded.people) - len(await unclaimed.skipped(database, loaded.people))
        print(f"\nDry run: nothing written. Add --write to seed {plural(count, 'book')}.")
        return 0
    await ensure_book_indexes(database)
    from trove.auth.claims import ensure_claim_indexes

    await ensure_claim_indexes(database)
    passed_over = await unclaimed.skipped(database, loaded.people)
    books = await unclaimed.seed(database, loaded.people)
    print(f"\nSeeded {plural(len(books), 'unclaimed book')}.")
    if claimed := sum(reason == "claimed" for reason in passed_over.values()):
        print(
            f"Skipped {plural(claimed, 'book')} claimed by {'its member' if claimed == 1 else 'their members'}."
        )
    if gone := len(passed_over) - claimed:
        print(f"Skipped {gone} deleted for good.")
    if arguments.tag:
        print(f"Tagged {await _tag(database, books)} of them for search.")
    else:
        print("Not tagged for search yet: add --tag, or run scripts/tag_books.py --write.")
    return 0


async def main(argv: list[str]) -> int:
    arguments = _arguments(argv)
    settings = get_settings()
    if refusal := _database_allowed(settings, arguments.live):
        print(refusal, file=sys.stderr)
        return 1
    client = connect(settings.mongodb_uri)
    try:
        print(f"Database: {settings.mongodb_database}\n")
        return await run(client[settings.mongodb_database], arguments)
    finally:
        await client.close()


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1:])))
