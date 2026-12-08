"""One-off changes to stored interviews. Each is safe to run again: it touches only what is still in the old shape."""

from pymongo.asynchronous.database import AsyncDatabase

from trove.books.migrations import chapter_with_text


def _with_text(chapters: list[dict] | None, bodies: dict) -> list[dict] | None:
    if chapters is None:
        return None
    # Chapter texts were kept beside the pool, by chapter id, until 2026-12-05.
    return [
        chapter_with_text(
            {**c, "body": c.get("body") or bodies.get(c.get("id") or "")} if "text" not in c else c
        )
        for c in chapters
    ]


def migrated(interview: dict) -> dict:
    """The `$set` that gives every chapter this interview keeps one `text`. Empty when there's nothing to do."""
    bodies = interview.get("bodies") or {}
    updates: dict = {}
    draft = interview.get("draft") or {}
    if any("text" not in c for c in draft.get("pool") or []):
        updates["draft.pool"] = _with_text(draft["pool"], bodies)
    for key, entry in (interview.get("prepared") or {}).items():
        chapters = ((entry or {}).get("book") or {}).get("chapters")
        if any("text" not in c for c in chapters or []):
            updates[f"prepared.{key}.book.chapters"] = _with_text(chapters, bodies)
    changes = (interview.get("proposal") or {}).get("changes")
    if any("text" not in c or (c.get("current") and "text" not in c["current"]) for c in changes or []):
        updates["proposal.changes"] = [
            {
                **chapter_with_text(c),
                "current": chapter_with_text(c["current"]) if c.get("current") else c.get("current"),
            }
            for c in changes
        ]
    for field in ("removed_chapters", "declined_changes"):
        if any("text" not in c for c in interview.get(field) or []):
            updates[field] = [chapter_with_text(c) for c in interview[field]]
    return updates


async def chapter_text(database: AsyncDatabase, *, dry_run: bool = False) -> int:
    """Give every chapter an interview keeps (its pool, the books prepared for each title, open changes, and
    what the member removed or declined) one `text`. Returns how many interviews changed."""
    changed = 0
    fields = {
        "draft": 1,
        "prepared": 1,
        "proposal": 1,
        "removed_chapters": 1,
        "declined_changes": 1,
        "bodies": 1,
    }
    async for interview in database.interviews.find({}, fields):
        updates = migrated(interview)
        if not updates and "bodies" not in interview:
            continue
        changed += 1
        if not dry_run:
            # Only if nothing it read has changed since: a member mid-interview may save between the read and
            # this write, and their newer pool wins. The interview is then left for the next run.
            unchanged = {field: interview.get(field, {"$exists": False}) for field in fields}
            await database.interviews.update_one(
                {"_id": interview["_id"], **unchanged},
                {"$set": updates, "$unset": {"bodies": ""}} if updates else {"$unset": {"bodies": ""}},
            )
    return changed
