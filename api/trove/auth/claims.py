"""Claim records for books made for people who haven't joined yet (books/unclaimed.py).

One record per unclaimed book, keyed by the book's id. It holds who the book is for and is private: no route
returns any of it. Later, a member will claim their book with an emailed token (not built yet: no outreach, no
claim flow). Auth owns these because a claim is how an outside person becomes the author of an existing book,
which is account territory, and because the email is contact information like the `users` collection's.

    _id         the book's id
    key         the seed file's stable key for the person
    email       where the claim email will go; lowercased, one book per address. Absent until we have one.
    token_hash  the claim token's hash once one is sent; null until then
    source      free-form notes on the person and their interview material, to personalise their interview later
    created_at, updated_at
"""

from datetime import UTC, datetime

from pymongo.asynchronous.database import AsyncDatabase


async def ensure_claim_indexes(database: AsyncDatabase) -> None:
    # One unclaimed book per person: two seed files with one address are a mistake, not two people. Partial, because
    # a book can be seeded before we have its person's address (Josef, 2026-12-09).
    existing = await database.book_claims.index_information()
    if "book_claims_email_unique" in existing:
        await database.book_claims.drop_index("book_claims_email_unique")
    await database.book_claims.create_index(
        "email",
        unique=True,
        partialFilterExpression={"email": {"$type": "string"}},
        name="book_claims_email_unique_present",
    )


async def save_claim(
    database: AsyncDatabase, *, book_id: str, key: str, email: str | None, source: object
) -> None:
    """Add or refresh the claim record for an unclaimed book. A token already sent is kept."""
    now = datetime.now(UTC)
    await database.book_claims.update_one(
        {"_id": book_id},
        {
            "$set": {
                "key": key,
                "source": source,
                "updated_at": now,
                **({"email": email.strip().lower()} if email else {}),
            },
            # A file whose address was taken out drops it here too.
            **({} if email else {"$unset": {"email": ""}}),
            "$setOnInsert": {"token_hash": None, "created_at": now},
        },
        upsert=True,
    )


async def claimed_emails(database: AsyncDatabase, emails: list[str]) -> dict[str, str]:
    """Which of these addresses already have a claim record, as {email: book_id}, so a seed can spot one
    address used for two different people."""
    found = database.book_claims.find({"email": {"$in": emails}}, {"email": 1})
    return {claim["email"]: claim["_id"] async for claim in found}


async def remove_claims(database: AsyncDatabase, book_ids: list[str]) -> int:
    return (await database.book_claims.delete_many({"_id": {"$in": book_ids}})).deleted_count
