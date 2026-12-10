"""Bookmarks: the books a member has kept for later (docs/design/decisions.md, 2026-12-09, Bookmarks).

Private to the member who made them: nothing about them is public or counted. Any book on the shelf can be
bookmarked, unclaimed and sample books too. A bookmark whose book has left the shelf stays, and shows again if
the book comes back.
"""

from datetime import UTC, datetime

from pymongo import DESCENDING
from pymongo.asynchronous.database import AsyncDatabase

from trove.auth.service import on_account_deleted


async def ensure_indexes(database: AsyncDatabase) -> None:
    await database.bookmarks.create_index(
        [("member_id", 1), ("book_id", 1)], unique=True, name="bookmarks_member_book_unique"
    )
    await database.bookmarks.create_index(
        [("member_id", 1), ("created_at", DESCENDING)], name="bookmarks_member_newest_first"
    )


async def bookmark(database: AsyncDatabase, member_id: str, book_id: str) -> None:
    """Keep the book for the member. Safe to repeat: a second bookmark keeps the first one's time."""
    await database.bookmarks.update_one(
        {"member_id": member_id, "book_id": book_id},
        {"$setOnInsert": {"created_at": datetime.now(UTC)}},
        upsert=True,
    )


async def unbookmark(database: AsyncDatabase, member_id: str, book_id: str) -> None:
    await database.bookmarks.delete_one({"member_id": member_id, "book_id": book_id})


async def is_bookmarked(database: AsyncDatabase, member_id: str, book_id: str) -> bool:
    return await database.bookmarks.count_documents({"member_id": member_id, "book_id": book_id}, limit=1) > 0


async def bookmarked_ids(database: AsyncDatabase, member_id: str) -> list[str]:
    """The member's bookmarked book ids, newest first."""
    found = database.bookmarks.find({"member_id": member_id}, {"book_id": 1}).sort("created_at", DESCENDING)
    return [mark["book_id"] async for mark in found]


@on_account_deleted
async def delete_bookmarks_of(database: AsyncDatabase, user_id: str) -> None:
    """Account deletion: the member's bookmarks go. Bookmarks others made of their book point at a book that is
    no longer on the shelf, so they show nowhere."""
    await database.bookmarks.delete_many({"member_id": user_id})
