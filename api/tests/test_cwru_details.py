"""City, program and class year (board CwruFields, Josef 2026-12-09): optional, stored on the member, and handed to
their book's search facts as what they declared. Never shown to readers."""

import pytest

from tests.test_growing_books import first_interview, member, shelve_book
from tests.test_member_facts import demo_ai  # noqa: F401 (the scripted Librarian for the interview)


async def test_a_member_sets_changes_and_clears_their_details(client):
    person = await member(client, "details@case.edu")
    me = (await client.get("/auth/me", headers=person["headers"])).json()
    assert (me["city"], me["program"], me["class_year"]) == (None, None, None)

    saved = await client.put(
        "/auth/me/cwru",
        json={"city": " Cleveland ", "program": "MBA", "class_year": 2019},
        headers=person["headers"],
    )
    assert saved.status_code == 200
    assert (saved.json()["city"], saved.json()["program"], saved.json()["class_year"]) == (
        "Cleveland",
        "MBA",
        2019,
    )
    me = (await client.get("/auth/me", headers=person["headers"])).json()
    assert (me["city"], me["program"], me["class_year"]) == ("Cleveland", "MBA", 2019)

    # An empty field clears it; one left out clears it too (the web always sends all three).
    cleared = await client.put(
        "/auth/me/cwru", json={"city": "", "program": "MBA"}, headers=person["headers"]
    )
    assert (cleared.json()["city"], cleared.json()["class_year"]) == (None, None)
    me = (await client.get("/auth/me", headers=person["headers"])).json()
    assert (me["city"], me["program"], me["class_year"]) == (None, "MBA", None)


@pytest.mark.parametrize(
    "body",
    [
        {"class_year": 1850},
        {"class_year": "2019"},
        {"program": "x" * 121},
        {"city": "Two\nlines"},
        {"school": "Weatherhead"},
    ],
)
async def test_details_are_checked(client, body):
    person = await member(client, "checked@case.edu")
    assert (await client.put("/auth/me/cwru", json=body, headers=person["headers"])).status_code == 422


async def test_details_need_sign_in(client):
    assert (await client.put("/auth/me/cwru", json={"city": "Cleveland"})).status_code == 401


async def test_details_reach_an_existing_books_search_facts(client, database):
    person = await member(client, "booked@case.edu")
    book = await shelve_book(database, person["id"])
    await client.put(
        "/auth/me/cwru",
        json={"city": "Akron", "program": "BS Biomedical Engineering", "class_year": 2017},
        headers=person["headers"],
    )
    record = await database.search_facts.find_one({"_id": book["_id"]})
    assert record["by"]["declared"] == {
        "schools": [{"program": "BS Biomedical Engineering", "year": 2017}],
        "phrases": [{"kind": "place", "text": "Akron"}],
    }
    # Cleared, the declared part goes.
    await client.put("/auth/me/cwru", json={}, headers=person["headers"])
    record = await database.search_facts.find_one({"_id": book["_id"]})
    assert record is None or "declared" not in record.get("by", {})
    # Never shown to a reader.
    opened = await client.get(f"/books/{book['_id']}", headers=person["headers"])
    assert "Akron" not in opened.text


async def test_details_given_before_the_interview_reach_the_book_it_makes(client, database):
    person = await member(client, "early@case.edu")
    await client.put(
        "/auth/me/cwru",
        json={"city": "Cleveland", "program": "MD", "class_year": 2027},
        headers=person["headers"],
    )
    await first_interview(client, person)
    book = await database.books.find_one({"author_id": person["id"]})
    record = await database.search_facts.find_one({"_id": book["_id"]})
    assert record["by"]["declared"]["phrases"] == [{"kind": "place", "text": "Cleveland"}]
    assert record["by"]["declared"]["schools"] == [{"program": "MD", "year": 2027}]
