"""Unclaimed books that were deleted stay gone for good (Josef, 2026-12-07): a reseed never brings one back.

A tombstone is written when a seeded book is removed (`seed_unclaimed.py --remove`, usually because its person
asked) and when a claimed one is deleted with its member's account. Seeding skips a tombstoned person; only
`seed_unclaimed.py --unforget KEY` lifts one. Owned by books, in `unclaimed_tombstones`:

    _id         the seeded book's id, which is fixed by the person's key (unclaimed.book_id_of): enough to
                recognise the key again without keeping a name for someone who asked to be removed
    reason      "removed" (by the seeder) or "deleted" (with the claimed book's account)
    created_at

Kept apart from `unclaimed.py` so `service.py` can write one without importing the seeder.
"""

from datetime import UTC, datetime

from pymongo.asynchronous.database import AsyncDatabase


async def bury(database: AsyncDatabase, book_ids: list[str], reason: str) -> None:
    """Record these seeded books as deleted for good. The first reason is kept."""
    now = datetime.now(UTC)
    for book_id in book_ids:
        await database.unclaimed_tombstones.update_one(
            {"_id": book_id},
            {"$setOnInsert": {"reason": reason, "created_at": now}},
            upsert=True,
        )


async def buried(database: AsyncDatabase, book_ids: list[str]) -> dict[str, str]:
    """Which of these books are deleted for good, as {book_id: reason}."""
    found = database.unclaimed_tombstones.find({"_id": {"$in": book_ids}}, {"reason": 1})
    return {stone["_id"]: stone["reason"] async for stone in found}


async def unbury(database: AsyncDatabase, book_ids: list[str]) -> int:
    return (await database.unclaimed_tombstones.delete_many({"_id": {"$in": book_ids}})).deleted_count
