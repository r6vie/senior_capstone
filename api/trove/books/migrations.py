"""One-off changes to stored books. Each is safe to run again: it touches only what is still in the old shape."""

from pymongo.asynchronous.database import AsyncDatabase

from trove.books.models import STRATA_TO_WATERCOLOR


def chapter_with_text(chapter: dict) -> dict:
    """A chapter from before 2026-12-05 (a `summary`, maybe a longer `body`) as one `text`. The body, where
    there is one, is the closer of the two to a chapter's text now, and whether the member wrote it carries over."""
    if "text" in chapter and not set(OLD_KEYS) & chapter.keys():
        return chapter
    # A text saved after the deploy, on a chapter still in the old shape, is the newest words.
    text = chapter.get("text") or chapter.get("body") or chapter.get("summary") or ""
    edited = bool(chapter.get("text_edited") or chapter.get("body_edited"))
    kept = {key: value for key, value in chapter.items() if key not in ("summary", "body", "body_edited")}
    return {**kept, "text": text, **({"text_edited": True} if edited else {})}


OLD_KEYS = ("summary", "body", "body_edited")


def _old(chapters: list[dict] | None) -> bool:
    return any(chapter_with_text(chapter) is not chapter for chapter in chapters or [])


async def chapter_text(database: AsyncDatabase, *, dry_run: bool = False) -> int:
    """Give every book's chapters, and the copy kept for undo, one `text`. Returns how many books changed."""
    changed = 0
    old = [{key: {"$exists": True}} for key in OLD_KEYS] + [{"text": {"$exists": False}}]
    query = {
        "$or": [
            {"chapters": {"$elemMatch": {"$or": old}}},
            {"previous_version.chapters": {"$elemMatch": {"$or": old}}},
        ]
    }
    async for book in database.books.find(query, {"chapters": 1, "previous_version": 1}):
        updates = {}
        if _old(book.get("chapters")):
            updates["chapters"] = [chapter_with_text(c) for c in book["chapters"]]
        previous = (book.get("previous_version") or {}).get("chapters")
        if _old(previous):
            updates["previous_version.chapters"] = [chapter_with_text(c) for c in previous]
        if not updates:
            continue
        changed += 1
        if not dry_run:
            # Only if the chapters are still as read, so a member's edit saved meanwhile isn't lost.
            await database.books.update_one(
                {"_id": book["_id"], "chapters": book["chapters"]}, {"$set": updates}
            )
    return changed


async def strata_designs(database: AsyncDatabase, *, dry_run: bool = False) -> int:
    """Rewrite each chosen strata design as its watercolour repainting (2026-12-05), so the member keeps the same
    picture. Returns how many books changed."""
    changed = 0
    async for book in database.books.find({"design": {"$in": list(STRATA_TO_WATERCOLOR)}}, {"design": 1}):
        changed += 1
        if not dry_run:
            # Only if the design is still as read, so a choice the member made meanwhile stands.
            await database.books.update_one(
                {"_id": book["_id"], "design": book["design"]},
                {"$set": {"design": STRATA_TO_WATERCOLOR[book["design"]]}},
            )
    return changed
