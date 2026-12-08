from datetime import UTC, datetime, timedelta

import pytest

from trove.checkouts import router as checkouts_router
from trove.checkouts.service import fully_checked_out, get_checkout_for

NOW = datetime.now(UTC).replace(microsecond=0)
UNAVAILABLE = "This book isn\u2019t available right now."
PASSWORD = "a long test passphrase"


def book(book_id: str, author_id: str, **fields) -> dict:
    return {
        "_id": book_id,
        "author_id": author_id,
        "author_name": "Jordan Lee",
        "title": f"The book {book_id}",
        "cover_style": "cover-1",
        "blurb": None,
        "chapters": [{"id": "c1", "title": "One thing", "text": "About it.", "quotes": ["My words."]}],
        "copies": 3,
        "status": "on_shelf",
        "published_at": NOW,
        "created_at": NOW,
        "updated_at": NOW,
        **fields,
    }


async def member(client, database, name: str, *, with_book: bool = True) -> tuple[str, dict]:
    """Sign up `name` and give them a book on the shelf; returns (user id, auth headers)."""
    email = f"{name.lower()}@example.com"
    account = (
        await client.post(
            "/auth/signup",
            json={"first_name": name, "last_name": "Lee", "email": email, "password": PASSWORD},
        )
    ).json()
    login = await client.post("/auth/login", json={"email": email, "password": PASSWORD})
    if with_book:
        await database.books.insert_one(
            book(f"book-of-{name.lower()}", account["id"], title=f"{name}'s book")
        )
    return account["id"], {"Authorization": f"Bearer {login.json()['access_token']}"}


async def check_out(client, headers, book_id: str, card: str = "I'd love to hear about this."):
    return await client.post("/checkouts", json={"book_id": book_id, "card": card}, headers=headers)


class Sent(list):
    """New-checkout emails; `accepted` holds the checkout-accepted ones."""

    accepted: list


@pytest.fixture
def sent(monkeypatch):
    """Records the checkout emails instead of sending them."""
    calls = Sent()
    calls.accepted = []

    async def record(database, **details):
        calls.append(details)

    async def record_accepted(database, **details):
        calls.accepted.append(details)

    monkeypatch.setattr(checkouts_router, "notify_checkout_requested", record)
    monkeypatch.setattr(checkouts_router, "notify_checkout_accepted", record_accepted)
    return calls


async def test_checkouts_require_sign_in(client):
    assert (await client.get("/checkouts")).status_code == 401
    assert (await client.post("/checkouts", json={"book_id": "b", "card": "Hi"})).status_code == 401
    assert (await client.post("/checkouts/x/accept")).status_code == 401


async def test_check_out_then_author_accepts(client, database, sent):
    author_id, author = await member(client, database, "Maya")
    _, reader = await member(client, database, "Sam")

    response = await check_out(client, reader, "book-of-maya")
    assert response.status_code == 201
    checkout = response.json()
    assert checkout["status"] == "waiting"
    assert checkout["book_title"] == "Maya's book"
    assert checkout["author_name"] == "Maya Lee"
    assert checkout["expires_at"] is not None
    assert sent == [
        {
            "checkout_id": checkout["id"],
            "author_id": author_id,
            "reader_name": "Sam Lee",
            "book_title": "Maya's book",
            "message": "I'd love to hear about this.",
            "answer_days": 7,
        }
    ]

    lending = (await client.get("/checkouts", headers=author)).json()["lending"]
    assert [item["reader_name"] for item in lending] == ["Sam Lee"]
    assert lending[0]["reader_book"] == {"id": "book-of-sam", "title": "Sam's book", "design": None}
    assert lending[0]["card"] == "I'd love to hear about this."
    assert "message" not in lending[0] and "message" not in checkout
    assert lending[0]["status"] == "waiting"

    accepted = await client.post(f"/checkouts/{checkout['id']}/accept", headers=author)
    assert accepted.status_code == 200
    assert accepted.json()["status"] == "accepted"
    reading = (await client.get("/checkouts", headers=reader)).json()["reading"]
    assert reading[0]["status"] == "accepted"
    assert reading[0]["expires_at"] is None

    # Answering twice is refused, and only the author can answer.
    assert (await client.post(f"/checkouts/{checkout['id']}/accept", headers=author)).status_code == 409
    assert (await client.post(f"/checkouts/{checkout['id']}/decline", headers=reader)).status_code == 404


async def test_you_needn_t_have_a_book_of_your_own(client, database, sent):
    _, author = await member(client, database, "Maya")
    _, reader = await member(client, database, "Sam", with_book=False)
    response = await check_out(client, reader, "book-of-maya")
    assert response.status_code == 201
    assert len(sent) == 1
    lending = (await client.get("/checkouts", headers=author)).json()["lending"]
    assert lending[0]["reader_book"] is None


async def test_a_draft_isn_t_shown_to_the_author(client, database, sent):
    _, author = await member(client, database, "Maya")
    reader_id, reader = await member(client, database, "Sam", with_book=False)
    await database.books.insert_one(book("sams-draft", reader_id, status="draft"))
    assert (await check_out(client, reader, "book-of-maya")).status_code == 201
    lending = (await client.get("/checkouts", headers=author)).json()["lending"]
    assert lending[0]["reader_book"] is None


async def test_the_author_sees_the_reader_s_cover_design(client, database, sent):
    _, author = await member(client, database, "Maya")
    reader_id, reader = await member(client, database, "Sam", with_book=False)
    await database.books.insert_one(book("sams", reader_id, title="Sam's", design="watercolor/lake"))
    await check_out(client, reader, "book-of-maya")
    lending = (await client.get("/checkouts", headers=author)).json()["lending"]
    assert lending[0]["reader_book"] == {"id": "sams", "title": "Sam's", "design": "watercolor/lake"}


async def test_the_card_is_stored_where_the_note_was(client, database, sent):
    # So checkouts from before the card read the same way, with no migration.
    await member(client, database, "Maya")
    _, reader = await member(client, database, "Sam")
    await check_out(client, reader, "book-of-maya", "Stored as message.")
    stored = await database.checkouts.find_one({})
    assert stored["message"] == "Stored as message." and "card" not in stored
    assert (await client.get("/checkouts", headers=reader)).json()["reading"][0][
        "card"
    ] == "Stored as message."


async def test_you_cant_check_out_your_own_book(client, database, sent):
    _, maya = await member(client, database, "Maya")
    assert (await check_out(client, maya, "book-of-maya")).status_code == 409


async def test_books_off_the_shelf_are_unavailable(client, database, sent):
    await database.books.insert_one(book("draft", "author-1", status="draft"))
    _, reader = await member(client, database, "Sam")
    for book_id in ("draft", "no-such-book"):
        response = await check_out(client, reader, book_id)
        assert response.status_code == 404
        assert response.json()["detail"] == UNAVAILABLE


async def test_one_open_checkout_per_book(client, database, sent):
    await member(client, database, "Maya")
    _, reader = await member(client, database, "Sam")
    assert (await check_out(client, reader, "book-of-maya")).status_code == 201
    assert (await check_out(client, reader, "book-of-maya")).status_code == 409


async def test_a_reader_can_have_three_open_checkouts(client, database, sent):
    await database.books.insert_many([book(f"b{number}", f"author-{number}") for number in range(4)])
    _, reader = await member(client, database, "Sam")
    for number in range(3):
        assert (await check_out(client, reader, f"b{number}")).status_code == 201
    fourth = await check_out(client, reader, "b3")
    assert fourth.status_code == 409
    assert fourth.json()["detail"] == "You have three checkouts open."


async def test_a_book_leaves_the_shelf_when_every_copy_is_out(client, database, sent):
    await database.books.insert_one(book("one-copy", "author-1", copies=1))
    _, sam = await member(client, database, "Sam")
    _, ana = await member(client, database, "Ana")

    assert await fully_checked_out(database, [{"_id": "one-copy", "copies": 1}]) == set()
    assert (await check_out(client, sam, "one-copy")).status_code == 201
    assert await fully_checked_out(database, [{"_id": "one-copy", "copies": 1}]) == {"one-copy"}

    # The next reader is told only that it isn't available: no counts, no "fully booked".
    response = await check_out(client, ana, "one-copy")
    assert response.status_code == 409
    assert response.json()["detail"] == UNAVAILABLE


async def test_a_decline_looks_like_unavailable_and_waits_30_days(client, database, sent):
    _, author = await member(client, database, "Maya")
    _, reader = await member(client, database, "Sam")
    checkout_id = (await check_out(client, reader, "book-of-maya")).json()["id"]

    assert (await client.post(f"/checkouts/{checkout_id}/decline", headers=author)).status_code == 204
    reading = (await client.get("/checkouts", headers=reader)).json()["reading"]
    assert reading[0]["status"] == "unavailable"
    assert (await client.get("/checkouts", headers=author)).json()["lending"] == []
    assert await fully_checked_out(database, [{"_id": "book-of-maya", "copies": 1}]) == set()

    again = await check_out(client, reader, "book-of-maya")
    assert again.status_code == 409
    assert again.json()["detail"] == UNAVAILABLE

    await database.checkouts.update_one(
        {"_id": checkout_id}, {"$set": {"closed_at": NOW - timedelta(days=31)}}
    )
    assert (await check_out(client, reader, "book-of-maya")).status_code == 201


async def test_unanswered_checkouts_expire_after_7_days(client, database, sent):
    _, author = await member(client, database, "Maya")
    _, reader = await member(client, database, "Sam")
    checkout_id = (await check_out(client, reader, "book-of-maya")).json()["id"]
    saved = await database.checkouts.find_one({"_id": checkout_id})
    assert saved["expires_at"] - saved["created_at"] == timedelta(days=7)

    await database.checkouts.update_one(
        {"_id": checkout_id}, {"$set": {"expires_at": NOW - timedelta(minutes=1)}}
    )
    assert (await client.get("/checkouts", headers=reader)).json()["reading"][0]["status"] == "unavailable"
    assert (await client.get("/checkouts", headers=author)).json()["lending"] == []
    assert (await client.post(f"/checkouts/{checkout_id}/accept", headers=author)).status_code == 409
    # Same 30-day wait as a decline.
    assert (await check_out(client, reader, "book-of-maya")).json()["detail"] == UNAVAILABLE


async def test_a_reader_can_cancel_before_an_answer(client, database, sent):
    _, author = await member(client, database, "Maya")
    _, reader = await member(client, database, "Sam")
    checkout_id = (await check_out(client, reader, "book-of-maya")).json()["id"]

    # Before the yes, the author declines instead.
    assert (await client.post(f"/checkouts/{checkout_id}/cancel", headers=author)).status_code == 409
    cancelled = await client.post(f"/checkouts/{checkout_id}/cancel", headers=reader)
    assert cancelled.status_code == 204
    reading = (await client.get("/checkouts", headers=reader)).json()["reading"]
    assert [(item["status"], item["cancelled_by"]) for item in reading] == [("cancelled", "you")]
    # Cancelling frees the slot at once; there's no 30-day wait.
    second = await check_out(client, reader, "book-of-maya")
    assert second.status_code == 201
    assert (await client.post(f"/checkouts/{checkout_id}/cancel", headers=reader)).status_code == 409


async def test_get_checkout_for_only_its_reader_and_author(client, database, sent):
    author_id, _ = await member(client, database, "Maya")
    reader_id, reader = await member(client, database, "Sam")
    checkout_id = (await check_out(client, reader, "book-of-maya")).json()["id"]

    assert (await get_checkout_for(database, checkout_id, reader_id))["_id"] == checkout_id
    assert (await get_checkout_for(database, checkout_id, author_id))["_id"] == checkout_id
    assert await get_checkout_for(database, checkout_id, "someone-else") is None


async def test_the_card_is_required_and_short(client, database, sent):
    await member(client, database, "Maya")
    _, reader = await member(client, database, "Sam")
    assert (await check_out(client, reader, "book-of-maya", card="   ")).status_code == 422
    assert (await check_out(client, reader, "book-of-maya", card="x" * 1001)).status_code == 422
    assert sent == []


async def test_a_fully_lent_book_leaves_the_shelf_but_still_opens(client, database, sent):
    later = NOW + timedelta(seconds=1)
    await database.books.insert_one(book("one-copy", "author-1", copies=1, published_at=later))
    _, sam = await member(client, database, "Sam")

    async def shelf_ids(**params):
        response = await client.get("/books", params=params, headers=sam)
        return [entry["id"] for entry in response.json()["books"]], response.json()["next"]

    assert "one-copy" in (await shelf_ids())[0]
    assert (await check_out(client, sam, "one-copy")).status_code == 201

    ids, _ = await shelf_ids()
    assert "one-copy" not in ids
    assert ids == ["book-of-sam"]
    # A page stays full even when a hidden book falls inside it.
    assert (await shelf_ids(limit=1)) == (["book-of-sam"], None)
    # A direct link still opens it; only the shelf hides it.
    assert (await client.get("/books/one-copy", headers=sam)).status_code == 200


async def test_deleting_an_account_closes_its_open_checkouts_both_ways(client, database, sent):
    await database.books.insert_one(book("one-copy", "author-1", copies=1))
    maya_id, maya = await member(client, database, "Maya")
    sam_id, sam = await member(client, database, "Sam")
    await check_out(client, sam, "book-of-maya")
    await check_out(client, sam, "one-copy")
    await check_out(client, maya, "book-of-sam")
    # A checkout that was already over just goes; Ana gets no line.
    _, ana = await member(client, database, "Ana")
    over = (await check_out(client, sam, "book-of-ana")).json()["id"]
    assert (await client.post(f"/checkouts/{over}/cancel", headers=sam)).status_code == 204

    response = await client.request("DELETE", "/auth/me", json={"email": "sam@example.com"}, headers=sam)
    assert response.status_code == 204
    # Nothing of Sam's is left: not his id, his name or his card.
    assert (
        await database.checkouts.count_documents({"$or": [{"reader_id": sam_id}, {"author_id": sam_id}]}) == 0
    )
    assert (
        await database.checkouts.count_documents(
            {"message": "I'd love to hear about this.", "reader_id": None}
        )
        == 0
    )
    # The copy Sam had taken is free again.
    assert await fully_checked_out(database, [{"_id": "one-copy", "copies": 1}]) == set()

    page = (await client.get("/checkouts", headers=maya)).json()
    # Maya's lists no longer hold them; one line each says they closed.
    assert page["reading"] == []
    assert page["lending"] == []
    assert sorted((notice["book_title"], notice["you_were"]) for notice in page["closed"]) == [
        ("Maya's book", "author"),
        ("Sam's book", "reader"),
    ]
    # It stays until dismissed, or 14 days after the checkout closed.
    await database.checkouts.update_many(
        {"closed_reason": "account_deleted"}, {"$set": {"closed_at": NOW - timedelta(days=13, hours=23)}}
    )
    assert len((await client.get("/checkouts", headers=maya)).json()["closed"]) == 2
    await database.checkouts.update_many(
        {"closed_reason": "account_deleted"}, {"$set": {"closed_at": NOW - timedelta(days=14, minutes=1)}}
    )
    assert (await client.get("/checkouts", headers=maya)).json()["closed"] == []
    assert (
        await database.checkouts.count_documents({"closed_reason": "account_deleted", "author_id": maya_id})
        == 0
    )
    assert (await client.get("/checkouts", headers=ana)).json()["closed"] == []
    assert await database.checkouts.count_documents({"_id": over}) == 0


async def test_a_closed_notice_can_be_dismissed_and_has_no_conversation(client, database, sent):
    _, maya = await member(client, database, "Maya")
    _, sam = await member(client, database, "Sam")
    checkout_id = (await check_out(client, sam, "book-of-maya")).json()["id"]
    await client.post(f"/checkouts/{checkout_id}/accept", headers=maya)
    await client.request("DELETE", "/auth/me", json={"email": "sam@example.com"}, headers=sam)

    [notice] = (await client.get("/checkouts", headers=maya)).json()["closed"]
    assert notice["id"] == checkout_id
    assert (await client.get(f"/messages/{checkout_id}", headers=maya)).status_code == 404
    assert (await client.get(f"/meetings/{checkout_id}", headers=maya)).status_code == 404
    assert (await client.post(f"/checkouts/{checkout_id}/cancel", headers=maya)).status_code == 404
    assert (await client.post(f"/checkouts/{checkout_id}/hide", headers=maya)).status_code == 204
    assert (await client.get("/checkouts", headers=maya)).json()["closed"] == []


async def test_contact_details_are_revealed_to_both_only_on_accept(client, database, sent):
    author_id, author = await member(client, database, "Maya")
    reader_id, reader = await member(client, database, "Sam")
    await client.put("/auth/me/contact", json={"phone": "216-555-0142"}, headers=author)
    await client.put(
        "/auth/me/contact", json={"linkedin_url": "https://www.linkedin.com/in/sam-lee"}, headers=reader
    )
    checkout_id = (await check_out(client, reader, "book-of-maya")).json()["id"]

    # Before a yes, neither side sees the other's details.
    reading = (await client.get("/checkouts", headers=reader)).text
    lending = (await client.get("/checkouts", headers=author)).text
    assert "maya@example.com" not in reading and "216-555-0142" not in reading
    assert "sam@example.com" not in lending and "linkedin.com/in/sam-lee" not in lending

    accepted = await client.post(f"/checkouts/{checkout_id}/accept", headers=author)
    assert accepted.json()["reader_contact"] == {
        "email": "sam@example.com",
        "linkedin_url": "https://www.linkedin.com/in/sam-lee",
        "phone": None,
    }
    reading = (await client.get("/checkouts", headers=reader)).json()["reading"][0]
    assert reading["author_contact"] == {
        "email": "maya@example.com",
        "linkedin_url": None,
        "phone": "216-555-0142",
    }
    lending = (await client.get("/checkouts", headers=author)).json()["lending"][0]
    assert lending["reader_contact"]["email"] == "sam@example.com"

    assert sent.accepted == [
        {
            "checkout_id": checkout_id,
            "reader_id": reader_id,
            "author_id": author_id,
            "reader_name": "Sam Lee",
            "author_name": "Maya Lee",
            "book_title": "Maya's book",
        }
    ]


async def test_no_contact_details_after_a_decline(client, database, sent):
    _, author = await member(client, database, "Maya")
    _, reader = await member(client, database, "Sam")
    checkout_id = (await check_out(client, reader, "book-of-maya")).json()["id"]
    await client.post(f"/checkouts/{checkout_id}/decline", headers=author)

    reading = (await client.get("/checkouts", headers=reader)).json()["reading"][0]
    assert reading["author_contact"] is None
    assert "maya@example.com" not in str(reading)
    assert sent.accepted == []


async def test_checkout_times_come_back_in_utc(client, database, sent):
    await member(client, database, "Maya")
    _, reader = await member(client, database, "Sam")
    await check_out(client, reader, "book-of-maya")
    listed = (await client.get("/checkouts", headers=reader)).json()["reading"][0]
    assert listed["created_at"].endswith("Z")
    assert listed["expires_at"].endswith("Z")
