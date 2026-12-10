from datetime import timedelta

from tests.test_books import NOW, book, sign_in


async def test_bookmarks_need_sign_in(client, database):
    await database.books.insert_one(book(1))
    assert (await client.get("/books/bookmarks")).status_code == 401
    assert (await client.put("/books/book-1/bookmark")).status_code == 401
    assert (await client.delete("/books/book-1/bookmark")).status_code == 401
    # A visitor opens the book, never bookmarked.
    assert (await client.get("/books/book-1")).json()["bookmarked"] is False


async def test_bookmark_a_book_and_remove_it(client, database):
    await database.books.insert_many([book(1), book(2)])
    _, headers = await sign_in(client)

    assert (await client.get("/books/bookmarks", headers=headers)).json() == {"books": []}
    assert (await client.put("/books/book-1/bookmark", headers=headers)).status_code == 204
    # Repeating it is harmless.
    assert (await client.put("/books/book-1/bookmark", headers=headers)).status_code == 204
    assert (await client.get("/books/book-1", headers=headers)).json()["bookmarked"] is True
    assert (await client.get("/books/book-2", headers=headers)).json()["bookmarked"] is False
    listed = (await client.get("/books/bookmarks", headers=headers)).json()["books"]
    assert [card["id"] for card in listed] == ["book-1"]
    assert listed[0]["title"] == "Book 1"
    assert "chapters" not in listed[0]

    assert (await client.delete("/books/book-1/bookmark", headers=headers)).status_code == 204
    assert (await client.delete("/books/book-1/bookmark", headers=headers)).status_code == 204
    assert (await client.get("/books/book-1", headers=headers)).json()["bookmarked"] is False
    assert (await client.get("/books/bookmarks", headers=headers)).json() == {"books": []}


async def test_newest_bookmark_first(client, database):
    await database.books.insert_many([book(1), book(2), book(3)])
    _, headers = await sign_in(client)
    for book_id in ["book-2", "book-3", "book-1"]:
        await client.put(f"/books/{book_id}/bookmark", headers=headers)
    # Spread the times apart: the clock may not move between requests.
    for age, book_id in enumerate(["book-1", "book-3", "book-2"]):
        await database.bookmarks.update_one(
            {"book_id": book_id}, {"$set": {"created_at": NOW - timedelta(minutes=age)}}
        )
    listed = (await client.get("/books/bookmarks", headers=headers)).json()["books"]
    assert [card["id"] for card in listed] == ["book-1", "book-3", "book-2"]


async def test_bookmarks_are_private_to_the_member(client, database):
    await database.books.insert_one(book(1))
    _, headers = await sign_in(client)
    await client.put("/books/book-1/bookmark", headers=headers)
    other = {
        "first_name": "Rae",
        "last_name": "Jones",
        "email": "rae@example.com",
        "password": "a long test passphrase",
    }
    await client.post("/auth/signup", json=other)
    login = await client.post("/auth/login", json={"email": other["email"], "password": other["password"]})
    theirs = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert (await client.get("/books/bookmarks", headers=theirs)).json() == {"books": []}
    assert (await client.get("/books/book-1", headers=theirs)).json()["bookmarked"] is False


async def test_unclaimed_and_sample_books_can_be_bookmarked(client, database):
    await database.books.insert_many([book(1, unclaimed=True), book(2, is_sample=True)])
    _, headers = await sign_in(client)
    assert (await client.put("/books/book-1/bookmark", headers=headers)).status_code == 204
    assert (await client.put("/books/book-2/bookmark", headers=headers)).status_code == 204
    listed = (await client.get("/books/bookmarks", headers=headers)).json()["books"]
    assert {card["id"] for card in listed} == {"book-1", "book-2"}


async def test_not_a_book_off_the_shelf_nor_ones_own(client, database):
    account, headers = await sign_in(client)
    await database.books.insert_many([book(1, status="off_shelf"), book(2, author_id=account["id"])])
    assert (await client.put("/books/book-1/bookmark", headers=headers)).status_code == 404
    assert (await client.put("/books/missing/bookmark", headers=headers)).status_code == 404
    assert (await client.put("/books/book-2/bookmark", headers=headers)).status_code == 422


async def test_a_book_that_leaves_the_shelf_leaves_the_bookmarks_and_comes_back(client, database):
    await database.books.insert_one(book(1))
    _, headers = await sign_in(client)
    await client.put("/books/book-1/bookmark", headers=headers)
    await database.books.update_one({"_id": "book-1"}, {"$set": {"status": "off_shelf"}})
    assert (await client.get("/books/bookmarks", headers=headers)).json() == {"books": []}
    await database.books.update_one({"_id": "book-1"}, {"$set": {"status": "on_shelf"}})
    assert [
        card["id"] for card in (await client.get("/books/bookmarks", headers=headers)).json()["books"]
    ] == ["book-1"]


async def test_deleting_the_account_deletes_its_bookmarks(client, database):
    await database.books.insert_one(book(1))
    account, headers = await sign_in(client)
    await client.put("/books/book-1/bookmark", headers=headers)
    assert await database.bookmarks.count_documents({"member_id": account["id"]}) == 1
    deleted = await client.request("DELETE", "/auth/me", json={"email": "maya@example.com"}, headers=headers)
    assert deleted.status_code == 204
    assert await database.bookmarks.count_documents({"member_id": account["id"]}) == 0
