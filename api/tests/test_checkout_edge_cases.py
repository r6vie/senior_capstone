"""Edge cases from the 12-07 site-wide pass: blocks close the checkout, no reminders for a meeting that is off,
Did you meet? after Not yet, :45 time zones, and two readers picking one half-hour."""

import asyncio
from datetime import UTC, datetime, timedelta, timezone

import pytest

from tests.test_checkouts import check_out, member
from trove.checkouts import router as checkouts_router
from trove.meetings import service as meetings_service


@pytest.fixture(autouse=True)
def quiet(monkeypatch):
    async def nothing(*args, **details):
        return None

    monkeypatch.setattr(checkouts_router, "notify_checkout_requested", nothing)
    monkeypatch.setattr(checkouts_router, "notify_checkout_accepted", nothing)


async def accepted(client, database, reader="Sam", author="Maya"):
    _, maya = await member(client, database, author)
    _, sam = await member(client, database, reader)
    checkout_id = (await check_out(client, sam, f"book-of-{author.lower()}")).json()["id"]
    assert (await client.post(f"/checkouts/{checkout_id}/accept", headers=maya)).status_code == 200
    return checkout_id, maya, sam


def stretch(start: datetime, hours: float) -> dict:
    return {"start": start.isoformat(), "end": (start + timedelta(hours=hours)).isoformat()}


def tomorrow(hour: int) -> datetime:
    day = datetime.now(UTC) + timedelta(days=2)
    return day.replace(hour=hour, minute=0, second=0, microsecond=0)


# Ends table: "Reported and cancelled, or blocked -> messages close at once, for both".


async def test_block_alone_closes_an_accepted_checkout(client, database):
    checkout_id, maya, sam = await accepted(client, database)
    response = await client.post(
        f"/checkouts/{checkout_id}/report", json={"reason": "other", "block": True}, headers=maya
    )
    assert response.status_code == 204
    # The blocked reader should no longer be able to write to the author.
    sent = await client.post(f"/messages/{checkout_id}", json={"text": "Why?"}, headers=sam)
    assert sent.status_code == 409
    saved = await database.checkouts.find_one({"_id": checkout_id})
    assert saved["status"] == "cancelled"


async def test_block_on_a_waiting_request_closes_it(client, database):
    _, maya = await member(client, database, "Maya")
    _, sam = await member(client, database, "Sam")
    checkout_id = (await check_out(client, sam, "book-of-maya")).json()["id"]
    response = await client.post(
        f"/checkouts/{checkout_id}/report", json={"reason": "selling", "block": True}, headers=maya
    )
    assert response.status_code == 204
    # The reader can keep writing to her before the yes today, and the request still holds her copy.
    sent = await client.post(f"/messages/{checkout_id}", json={"text": "Hello again"}, headers=sam)
    assert sent.status_code == 409
    saved = await database.checkouts.find_one({"_id": checkout_id})
    assert saved["status"] == "cancelled"


# Reminder emails.


async def test_no_reminder_for_a_cancelled_meeting(client, database, monkeypatch):
    reminded = []

    async def record(database, **details):
        reminded.append(details["checkout_id"])

    monkeypatch.setattr(meetings_service, "notify_meeting_reminder", record)
    cancelled_id, _maya, sam = await accepted(client, database)
    await database.meetings.update_one(
        {"_id": cancelled_id},
        {
            "$set": {
                "start": datetime.now(UTC) + timedelta(hours=5),
                "reader_id": (await database.checkouts.find_one({"_id": cancelled_id}))["reader_id"],
                "author_id": (await database.checkouts.find_one({"_id": cancelled_id}))["author_id"],
                "book_title": "Maya's book",
                "times": {},
                "updated_at": datetime.now(UTC),
            }
        },
        upsert=True,
    )
    assert (await client.post(f"/checkouts/{cancelled_id}/cancel", headers=sam)).status_code == 204

    # Anyone opening any meeting page sends the due reminders.
    _, ana = await member(client, database, "Ana")
    other_id = (await check_out(client, sam, "book-of-ana")).json()["id"]
    await client.post(f"/checkouts/{other_id}/accept", headers=ana)
    await client.get(f"/meetings/{other_id}", headers=sam)

    assert cancelled_id not in reminded


# "Not yet", then a new time: after it passes, "Did you meet?" is this member's step again.


async def test_after_not_yet_and_a_new_time_did_you_meet_comes_back(client, database):
    checkout_id, maya, sam = await accepted(client, database)
    sam_id = (await database.checkouts.find_one({"_id": checkout_id}))["reader_id"]
    # 15 days after the yes with no time: the question is asked; Sam says "Not yet".
    await database.checkouts.update_one(
        {"_id": checkout_id}, {"$set": {"answered_at": datetime.now(UTC) - timedelta(days=15)}}
    )
    r = await client.post(f"/checkouts/{checkout_id}/met", json={"answer": "not_yet"}, headers=sam)
    assert r.status_code == 200
    # Said a day ago, so the new time below (moved into the past) comes after it.
    await database.checkouts.update_one(
        {"_id": checkout_id}, {"$set": {f"answers.{sam_id}.at": datetime.now(UTC) - timedelta(days=1)}}
    )
    # Maya paints free time; Sam picks a half-hour.
    share = await client.put(
        f"/meetings/{checkout_id}/free-time",
        json={"stretches": [stretch(tomorrow(15), 2), stretch(tomorrow(15) + timedelta(days=3), 2)]},
        headers=maya,
    )
    assert share.status_code == 200
    assert (
        await client.put(
            f"/meetings/{checkout_id}/pick", json={"start": tomorrow(15).isoformat()}, headers=sam
        )
    ).status_code == 200
    # The new meeting happens (moved into the past directly).
    await database.meetings.update_one(
        {"_id": checkout_id}, {"$set": {"start": datetime.now(UTC) - timedelta(hours=2)}}
    )
    [reading] = (await client.get("/checkouts", headers=sam)).json()["reading"]
    assert reading["did_you_meet"]["can_answer"] is True
    assert (reading["turn"], reading["step"]) == ("yours", "did_you_meet")


# Time zones whose offset isn't a whole half-hour (Nepal +05:45).


async def test_free_time_from_a_45_minute_zone_can_be_picked(client, database):
    checkout_id, maya, sam = await accepted(client, database)
    nepal = timezone(timedelta(hours=5, minutes=45))
    start = (datetime.now(nepal) + timedelta(days=2)).replace(hour=10, minute=0, second=0, microsecond=0)
    share = await client.put(
        f"/meetings/{checkout_id}/free-time", json={"stretches": [stretch(start, 2)]}, headers=maya
    )
    assert share.status_code == 200
    view = (await client.get(f"/meetings/{checkout_id}", headers=sam)).json()
    first = view["their_free_time"][0]["start"]
    # Whatever the server offers as pickable must be accepted by /pick.
    picked = await client.put(f"/meetings/{checkout_id}/pick", json={"start": first}, headers=sam)
    assert picked.status_code == 200, picked.json()


# Two readers pick the same half-hour of the same author at once: exactly one keeps it.


async def test_two_readers_pick_the_same_half_hour_at_once(client, database):
    first_id, maya, sam = await accepted(client, database)
    _, ana = await member(client, database, "Ana")
    second_id = (await check_out(client, ana, "book-of-maya")).json()["id"]
    await client.post(f"/checkouts/{second_id}/accept", headers=maya)
    at = tomorrow(15)
    for checkout_id in (first_id, second_id):
        await client.put(
            f"/meetings/{checkout_id}/free-time", json={"stretches": [stretch(at, 2)]}, headers=maya
        )
    results = await asyncio.gather(
        client.put(f"/meetings/{first_id}/pick", json={"start": at.isoformat()}, headers=sam),
        client.put(f"/meetings/{second_id}/pick", json={"start": at.isoformat()}, headers=ana),
    )
    assert sorted(r.status_code for r in results) == [200, 409]
    starts = [m.get("start") async for m in database.meetings.find({}, {"start": 1})]
    assert sum(1 for s in starts if s) == 1


async def test_opening_checkouts_sends_the_due_reminders(client, database, monkeypatch):
    # No scheduled job: a reminder mustn't wait on someone opening that very meeting's page.
    reminded = []

    async def record(database, **details):
        reminded.append(details["checkout_id"])

    monkeypatch.setattr(meetings_service, "notify_meeting_reminder", record)
    checkout_id, _, _ = await accepted(client, database)
    await database.meetings.update_one(
        {"_id": checkout_id}, {"$set": {"start": datetime.now(UTC) + timedelta(hours=5)}}
    )
    _, ana = await member(client, database, "Ana")
    await client.get("/checkouts", headers=ana)
    assert reminded == [checkout_id, checkout_id]
