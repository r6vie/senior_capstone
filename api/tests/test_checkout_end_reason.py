"""The author's side of an "unavailable" end says whether she declined it or it lapsed (board I7, I8, Josef
2026-12-08); the reader's side reads the same either way."""

from datetime import timedelta

from tests.test_checkout_ends import blocked
from tests.test_checkouts import NOW, check_out, member


async def ended_pair(client, database, *, decline: bool):
    _, maya = await member(client, database, "Maya")
    _, sam = await member(client, database, "Sam")
    checkout_id = (await check_out(client, sam, "book-of-maya")).json()["id"]
    if decline:
        assert (await client.post(f"/checkouts/{checkout_id}/decline", headers=maya)).status_code == 204
    else:
        await database.checkouts.update_one(
            {"_id": checkout_id}, {"$set": {"expires_at": NOW - timedelta(minutes=1)}}
        )
    author = (await client.get(f"/checkouts/{checkout_id}", headers=maya)).json()["lending"]
    reader = (await client.get(f"/checkouts/{checkout_id}", headers=sam)).json()["reading"]
    return author, reader


async def test_the_author_sees_she_declined(client, database):
    author, _ = await ended_pair(client, database, decline=True)
    assert author["ended"] == "unavailable"
    assert author["unavailable_because"] == "declined"


async def test_the_author_sees_it_lapsed(client, database):
    author, _ = await ended_pair(client, database, decline=False)
    assert author["ended"] == "unavailable"
    assert author["unavailable_because"] == "expired"


async def test_the_reader_cant_tell_a_decline_from_a_lapse(client, database):
    _, declined = await ended_pair(client, database, decline=True)
    await database.checkouts.delete_many({})
    await database.users.delete_many({})
    await database.books.delete_many({})
    _, lapsed = await ended_pair(client, database, decline=False)

    assert "unavailable_because" not in declined
    for view in (declined, lapsed):
        assert (view["status"], view["ended"]) == ("unavailable", "unavailable")
    # Nothing else in the two payloads differs except ids and times.
    varying = {"id", "created_at", "ended_at", "expires_at", "card"}
    assert {k: v for k, v in declined.items() if k not in varying} == {
        k: v for k, v in lapsed.items() if k not in varying
    }


async def test_open_and_blocked_checkouts_have_no_reason(client, database):
    checkout_id, (_, maya), (_, sam) = await blocked(client, database)
    author = (await client.get(f"/checkouts/{checkout_id}", headers=maya)).json()["lending"]
    assert author["ended"] == "closed"
    assert author["unavailable_because"] is None
    reader = (await client.get(f"/checkouts/{checkout_id}", headers=sam)).json()["reading"]
    assert reader["ended"] == "unavailable"
    assert "unavailable_because" not in reader

    _, lee = await member(client, database, "Lee")
    open_id = (await check_out(client, lee, "book-of-maya")).json()["id"]
    lending = (await client.get(f"/checkouts/{open_id}", headers=maya)).json()["lending"]
    assert lending["ended"] is None
    assert lending["unavailable_because"] is None
