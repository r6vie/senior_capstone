"""Sample books (books/samples.py) behave like unclaimed ones (Josef, 2026-12-07): on the shelf and in search, but
no checkout, no card, never the weekly pick or a recommendation. One rule, books.models.can_be_checked_out."""

import json

import pytest

from tests.fakes import text_message
from tests.test_checkouts import check_out, member
from trove.books.samples import sample_id, seed_samples
from trove.checkouts.service import CANT_CHECK_OUT

SAMPLE = sample_id(0)


@pytest.fixture
async def samples(database):
    await seed_samples(database)


async def test_samples_stay_on_the_shelf_but_can_t_be_checked_out(client, database, samples):
    await member(client, database, "Maya")
    client.cookies.clear()
    cards = (await client.get("/books", params={"limit": 50})).json()["books"]
    flags = {card["id"]: card["can_check_out"] for card in cards}
    assert flags[SAMPLE] is False
    assert [card["can_check_out"] for card in cards if card["title"] == "Maya's book"] == [True]
    opened = (await client.get(f"/books/{SAMPLE}")).json()
    assert (opened["can_check_out"], opened["unclaimed"]) == (False, False)


async def test_nobody_can_check_out_a_sample(client, database, samples, fake_claude):
    _, sam = await member(client, database, "Sam", with_book=False)
    response = await check_out(client, sam, SAMPLE)
    # The same answer as for an unclaimed book.
    assert (response.status_code, response.json()["detail"]) == (409, CANT_CHECK_OUT)
    assert await database.checkouts.count_documents({}) == 0
    for url, body in (
        ("/checkouts/card/question", {"book_id": SAMPLE}),
        ("/checkouts/card/draft", {"book_id": SAMPLE, "answer": "Poetry."}),
        ("/checkouts/start-note", {"book_id": SAMPLE}),
    ):
        refused = await client.post(url, json=body, headers=sam)
        assert (refused.status_code, refused.json()["detail"]) == (409, CANT_CHECK_OUT), url
    opening = await client.get(f"/checkouts/for-book/{SAMPLE}", headers=sam)
    assert (opening.status_code, opening.json()["detail"]) == (409, CANT_CHECK_OUT)
    assert fake_claude.requests == []


async def test_a_sample_is_never_recommended(client, database, samples, fake_claude):
    _, sam = await member(client, database, "Sam")
    await member(client, database, "Maya")
    fake_claude.responses.append(text_message("{}"))
    await client.get("/discovery/recommendation", headers=sam)
    sent = json.dumps(fake_claude.requests[0]["messages"]) if fake_claude.requests else ""
    assert SAMPLE not in sent and "sample-" not in sent


async def test_a_sample_is_never_the_weekly_pick(client, database, samples):
    maya_id, _ = await member(client, database, "Maya")
    await database.books.update_one(
        {"author_id": maya_id},
        {"$set": {"chapters.0.text": "Short. Pick the lab for the people, not the project."}},
    )
    from datetime import UTC, datetime

    from trove.discovery.service import week_of

    week = week_of(datetime.now(UTC))
    await database.weekly_picks.insert_one(
        {"_id": week, "book_id": SAMPLE, "quote": "A stored pick.", "chapter_title": "Anything"}
    )
    client.cookies.clear()
    pick = (await client.get("/discovery/pick")).json()
    assert pick["book"]["id"] == (await database.books.find_one({"author_id": maya_id}))["_id"]
    assert (await database.weekly_picks.find_one({"_id": week}) or {}).get("book_id") != SAMPLE
