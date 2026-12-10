"""Give the books written before the new book page what it needs (docs/design/system.md, "Build handoff: the book"):
a contents line under each chapter and Ask me about topics, from each book's own words (books/lines.py). A summary over
300 characters or a title over 60 is shortened, in the book's own words (Josef, 2026-12-09: "Yes, AI shortens"), and an
unclaimed or sample book's topics are fitted to four short ones. Safe to run again: it only fills what is missing or
too long.

    python3 scripts/backfill_book_lines.py                  # dry run on your dev database: writes nothing
    python3 scripts/backfill_book_lines.py --write          # your dev database (MONGODB_DATABASE)
    python3 scripts/backfill_book_lines.py --live --write   # trove_prod, at release only

    python3 scripts/backfill_book_lines.py --retitle            # dry run: prints before -> after, saves the plan
    python3 scripts/backfill_book_lines.py --retitle --write    # saves exactly the titles that dry run printed

--retitle gives members' books chapter titles that name a core experience, with the scene the old title named moved
to the contents line under it (books/retitle.py; Josef, 2026-12-09). Their chapter text is kept, and so is any title
the member wrote. The dry run makes one Sonnet call a book and keeps what it printed in retitle-<database>.json;
--write then saves that file as it is, with no AI, so what was spot-checked is what goes in. Delete the file for
fresh titles.

The dry run lists what each book needs, and shows each summary and title that would be shortened, before -> after, so
they can be read before anything is written: those few cost one Haiku call each. With --write each book costs one Haiku
call (well under a cent; the budget guard applies) unless AI_MODE=scripted, and is saved as soon as its call comes
back, so a run that stops part-way keeps what it did. --write writes its own new shortening, which may differ a
little from the dry run's.
"""

import asyncio
import json
import sys
from dataclasses import dataclass
from pathlib import Path

from fastapi import HTTPException

from trove.ai.client import get_claude
from trove.books import lines, retitle
from trove.books.models import MAX_TOPIC, MAX_TOPICS, can_be_checked_out
from trove.books.service import title_edited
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
    # Short enough but more than three: the first three are kept, strongest first, with no AI (Josef, 2026-12-09).
    trim: bool = False

    def any(self) -> bool:
        return bool(self.lines) or self.topics or self.summary or self.title or self.trim

    def describe(self) -> str:
        parts = [f"{len(self.lines)} lines"] if self.lines else []
        return ", ".join(
            parts + [name for name in ("topics", "summary", "title", "trim") if getattr(self, name)]
        )


def needs_of(book: dict) -> Needs:
    """What `book` is missing. A member's topics are written only if they never had any: [] is their choice."""
    topics = book.get("ask_me_about")
    # Any book's topic over the plate's 24 characters (Josef, 2026-12-09), a member's included: refitted in their words.
    too_long = topics is not None and any(len(topic) > MAX_TOPIC for topic in topics)
    return Needs(
        lines=[c["id"] for c in book["chapters"] if not c.get("contents_line")],
        topics=topics is None or too_long,
        trim=topics is not None and not too_long and len(topics) > MAX_TOPICS,
        summary=len(book.get("blurb") or "") > MAX_BLURB,
        title=len(book["title"]) > MAX_BOOK_TITLE,
    )


async def backfill(database, claude, book: dict, needs: Needs) -> lines.Fit:
    found = await lines.fit(
        claude, book, lines=needs.lines, topics=needs.topics, summary=needs.summary, title=needs.title
    )
    await lines.save_lines(database, book, found.lines)
    if needs.trim:
        await database.books.update_one(
            {"_id": book["_id"], "ask_me_about": book["ask_me_about"]},
            {"$set": {"ask_me_about": book["ask_me_about"][:MAX_TOPICS]}},
        )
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


def plan_path(database_name: str) -> Path:
    return Path(f"retitle-{database_name}.json")


async def plan_retitles(claude, books: list[dict]) -> tuple[dict[str, dict[str, list[str]]], float]:
    """Members' books, chapters retitled, printed before -> after. Book id to chapter id to [title, line]."""
    limit = asyncio.Semaphore(CONCURRENT_BOOKS)

    async def one(book: dict) -> tuple[dict, retitle.Retitle | None]:
        async with limit:
            try:
                return book, await retitle.retitle(claude, book)
            except Exception:  # shown as unchanged
                return book, None

    spent, plan = 0.0, {}
    for book, found in await asyncio.gather(*(one(book) for book in books)):
        spent += found.cost if found else 0.0
        if found and found.chapters:
            plan[book["_id"]] = {chapter_id: list(new) for chapter_id, new in found.chapters.items()}
        print(f"\n## {book['title']}")
        for chapter in book["chapters"]:
            new = found.chapters.get(chapter["id"]) if found else None
            if title_edited(chapter):
                print(f"- {chapter['title']}  (the member's own title: kept)")
            elif new is None:
                print(f"- {chapter['title']}  (no new title passed the checks: kept)")
            else:
                print(f"- {chapter['title']}\n  -> {new[0]}\n     {new[1]}")
    return plan, spent


async def save_retitles(database, book: dict, chapters: dict[str, list[str]]) -> int:
    """Each onto the chapter as it was read: one the member retitled or rewrote meanwhile keeps theirs."""
    saved = 0
    for chapter in book["chapters"]:
        if (new := chapters.get(chapter["id"])) is None:
            continue
        match = {"c.id": chapter["id"], "c.title": chapter["title"], "c.title_edited": {"$ne": True}}
        match |= {"c.text": chapter["text"]} if "text" in chapter else {}
        await database.books.update_one(
            {"_id": book["_id"]},
            {"$set": {"chapters.$[c].title": new[0], "chapters.$[c].contents_line": new[1]}},
            array_filters=[match],
        )
        saved += 1
    return saved


async def retitle_members(database, settings, books: list[dict], *, write: bool) -> int:
    members = {book["_id"]: book for book in books if can_be_checked_out(book)}
    path = plan_path(settings.mongodb_database)
    if write:
        if not path.exists():
            print(f"Run the dry run first: --write saves {path} as it is.", file=sys.stderr)
            return 1
        plan = json.loads(path.read_text())
        saved = 0
        for book_id, chapters in plan.items():
            if book_id in members:
                saved += await save_retitles(database, members[book_id], chapters)
        print(f"{settings.mongodb_database}: {saved} chapters retitled from {path} (no AI).")
        return 0
    try:
        claude = get_claude()
    except HTTPException as error:
        print(error.detail, file=sys.stderr)
        return 1
    plan, spent = await plan_retitles(claude, list(members.values()))
    path.write_text(json.dumps(plan, indent=1, ensure_ascii=False))
    print(
        f"\n{settings.mongodb_database}: {len(members)} members' books for ${spent:.3f}. Dry run: nothing written;"
        f" the titles above are in {path}, for --retitle --write."
    )
    return 0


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
        if "--retitle" in argv:
            return await retitle_members(database, settings, books, write=write)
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
