"""Checkouts v2 (Josef, 2026-12-07): cancelling after the yes, Report a problem and blocks, a confirmed half-hour
leaving the other checkouts' free time, the 7-day return and week of thanks, checking out the same author again,
whose turn it is, and removing closed checkouts and Past meets from your own index."""

from datetime import UTC, datetime, timedelta

import pytest

from tests.test_checkouts import check_out, member
from tests.test_meetings import iso, slot
from trove.checkouts import router as checkouts_router
from trove.checkouts.service import fully_checked_out

UNAVAILABLE = "This book isn't available right now."


@pytest.fixture(autouse=True)
def quiet_checkout_emails(monkeypatch):
    async def nothing(database, **details):
        return None

    monkeypatch.setattr(checkouts_router, "notify_checkout_requested", nothing)
    monkeypatch.setattr(checkouts_router, "notify_checkout_accepted", nothing)


@pytest.fixture
def emailed(monkeypatch):
    """The conversation messages the checkouts router asks to email about."""
    calls = []

    async def record(database, message):
        calls.append(message)

    monkeypatch.setattr(checkouts_router, "email_new_message", record)
    return calls


async def accepted(client, database, *, copies: int = 1):
    """Maya's book (one copy by default), checked out by Sam and accepted."""
    maya_id, maya = await member(client, database, "Maya")
    sam_id, sam = await member(client, database, "Sam")
    await database.books.update_one({"_id": "book-of-maya"}, {"$set": {"copies": copies}})
    checkout_id = (await check_out(client, sam, "book-of-maya")).json()["id"]
    await client.post(f"/checkouts/{checkout_id}/accept", headers=maya)
    return checkout_id, (maya_id, maya), (sam_id, sam)


async def page(client, headers) -> dict:
    return (await client.get("/checkouts", headers=headers)).json()


async def answer(client, headers, checkout_id, value):
    return await client.post(f"/checkouts/{checkout_id}/met", json={"answer": value}, headers=headers)


# Cancelling after the yes.


@pytest.mark.parametrize("who", ["reader", "author"])
async def test_either_person_can_cancel_after_the_yes(client, database, emailed, who):
    checkout_id, (_, maya), (_, sam) = await accepted(client, database)
    canceller, other = (sam, maya) if who == "reader" else (maya, sam)
    assert await fully_checked_out(database, [{"_id": "book-of-maya", "copies": 1}]) == {"book-of-maya"}

    response = await client.post(
        f"/checkouts/{checkout_id}/cancel", json={"note": "Something came up, sorry."}, headers=canceller
    )
    assert response.status_code == 204
    # The checkout ends and the copy returns.
    assert await fully_checked_out(database, [{"_id": "book-of-maya", "copies": 1}]) == set()
    [reading] = (await page(client, sam))["reading"]
    assert (reading["status"], reading["cancelled_by"], reading["turn"], reading["step"]) == (
        "cancelled",
        "you" if who == "reader" else "them",
        None,
        "closed",
    )
    # The author sees it closed until she removes it.
    [lending] = (await page(client, maya))["lending"]
    assert (lending["status"], lending["cancelled_by"]) == ("closed", "you" if who == "author" else "them")

    # The other person sees the note and the line; the conversation reads only.
    thread = (await client.get(f"/messages/{checkout_id}", headers=other)).json()
    assert [(m["kind"], m["text"]) for m in thread["messages"][1:]] == [
        ("message", "Something came up, sorry."),
        ("note", f"{'Sam' if who == 'reader' else 'Maya'} Lee cancelled this checkout."),
    ]
    assert thread["can_write"] is False
    assert (
        await client.post(f"/messages/{checkout_id}", json={"text": "Hi"}, headers=other)
    ).status_code == 409
    # One email about it, as for any new message.
    assert [(message["sender_id"], message["checkout_id"]) for message in emailed] == [(None, checkout_id)]
    # No meeting to arrange any more.
    assert (await client.get(f"/meetings/{checkout_id}", headers=other)).status_code == 404
    # Only once.
    assert (await client.post(f"/checkouts/{checkout_id}/cancel", headers=other)).status_code == 409


async def test_cancelling_needs_no_note(client, database, emailed):
    checkout_id, _, (_, sam) = await accepted(client, database)
    assert (await client.post(f"/checkouts/{checkout_id}/cancel", headers=sam)).status_code == 204
    thread = (await client.get(f"/messages/{checkout_id}", headers=sam)).json()
    assert [m["kind"] for m in thread["messages"]] == ["checkout_note", "note"]


async def test_the_note_is_a_message_s_length(client, database, emailed):
    checkout_id, _, (_, sam) = await accepted(client, database)
    long = await client.post(f"/checkouts/{checkout_id}/cancel", json={"note": "x" * 2001}, headers=sam)
    assert long.status_code == 422


async def test_only_its_two_people_can_cancel(client, database, emailed):
    checkout_id, _, _ = await accepted(client, database)
    _, ana = await member(client, database, "Ana")
    assert (await client.post(f"/checkouts/{checkout_id}/cancel", headers=ana)).status_code == 404


async def test_after_the_author_cancels_the_reader_waits_30_days(client, database, emailed):
    checkout_id, (_, maya), (_, sam) = await accepted(client, database)
    await client.post(f"/checkouts/{checkout_id}/cancel", headers=maya)
    again = await check_out(client, sam, "book-of-maya")
    assert (again.status_code, again.json()["detail"]) == (409, UNAVAILABLE)
    await database.checkouts.update_one(
        {"_id": checkout_id}, {"$set": {"closed_at": datetime.now(UTC) - timedelta(days=31)}}
    )
    assert (await check_out(client, sam, "book-of-maya")).status_code == 201


async def test_after_the_reader_cancels_they_can_check_it_out_again(client, database, emailed):
    checkout_id, _, (_, sam) = await accepted(client, database)
    await client.post(f"/checkouts/{checkout_id}/cancel", headers=sam)
    assert (await check_out(client, sam, "book-of-maya")).status_code == 201


# Report a problem.


async def test_a_report_is_stored_for_the_team_only(client, database, emailed):
    checkout_id, (maya_id, maya), (sam_id, sam) = await accepted(client, database)
    response = await client.post(
        f"/checkouts/{checkout_id}/report",
        json={"reason": "Made me uncomfortable", "details": "He kept asking for a job."},
        headers=maya,
    )
    assert response.status_code == 204
    [saved] = await database.checkout_reports.find().to_list()
    assert (saved["reporter_id"], saved["reporter_role"], saved["other_id"], saved["reason"]) == (
        maya_id,
        "author",
        sam_id,
        "Made me uncomfortable",
    )
    assert saved["details"] == "He kept asking for a job." and saved["blocked"] is False
    # Nothing changes for Sam, and he can't tell.
    [reading] = (await page(client, sam))["reading"]
    assert reading["status"] == "accepted"
    thread = (await client.get(f"/messages/{checkout_id}", headers=sam)).json()
    assert len(thread["messages"]) == 1
    assert emailed == []


async def test_a_report_can_also_cancel_without_telling_why(client, database, emailed):
    checkout_id, _, (_, sam) = await accepted(client, database)
    response = await client.post(
        f"/checkouts/{checkout_id}/report",
        json={"reason": "Didn't show up", "details": "Private words.", "cancel": True},
        headers=sam,
    )
    assert response.status_code == 204
    assert (await page(client, sam))["reading"][0]["status"] == "cancelled"
    thread = (await client.get(f"/messages/{checkout_id}", headers=sam)).json()
    texts = " ".join(m["text"] for m in thread["messages"])
    assert "Private words" not in texts and "Didn't show up" not in texts
    assert thread["messages"][-1]["text"] == "Sam Lee cancelled this checkout."


async def test_reporting_after_the_reading_and_bad_reports(client, database, emailed):
    checkout_id, _, (_, sam) = await accepted(client, database)
    await database.checkouts.update_one(
        {"_id": checkout_id}, {"$set": {"answered_at": datetime.now(UTC) - timedelta(days=15)}}
    )
    await answer(client, sam, checkout_id, "no")
    # "No" closes it with a quiet Report a problem.
    url = f"/checkouts/{checkout_id}/report"
    assert (await client.post(url, json={"reason": "No-show"}, headers=sam)).status_code == 204
    # Nothing left to cancel; a reason is needed; only the two of them.
    assert (
        await client.post(url, json={"reason": "No-show", "cancel": True}, headers=sam)
    ).status_code == 409
    assert (await client.post(url, json={"reason": " "}, headers=sam)).status_code == 422
    _, ana = await member(client, database, "Ana")
    assert (await client.post(url, json={"reason": "No-show"}, headers=ana)).status_code == 404


async def test_an_author_can_block_a_reader_from_her_book(client, database, emailed):
    checkout_id, (maya_id, maya), (sam_id, sam) = await accepted(client, database)
    # Readers can't block.
    by_reader = await client.post(
        f"/checkouts/{checkout_id}/report", json={"reason": "Rude", "block": True}, headers=sam
    )
    assert by_reader.status_code == 422
    assert await database.checkout_reports.count_documents({}) == 0

    response = await client.post(
        f"/checkouts/{checkout_id}/report",
        json={"reason": "Rude", "block": True, "cancel": True},
        headers=maya,
    )
    assert response.status_code == 204
    assert await database.checkout_blocks.count_documents({"author_id": maya_id, "reader_id": sam_id}) == 1
    # Sam sees what any turned-away reader sees, even after the 30 days.
    await database.checkouts.update_one(
        {"_id": checkout_id}, {"$set": {"closed_at": datetime.now(UTC) - timedelta(days=60)}}
    )
    again = await check_out(client, sam, "book-of-maya")
    assert (again.status_code, again.json()["detail"]) == (409, UNAVAILABLE)
    # Only Maya's book: Sam can still check out others, and others can check out Maya's.
    _, ana = await member(client, database, "Ana")
    assert (await check_out(client, sam, "book-of-ana")).status_code == 201
    assert (await check_out(client, ana, "book-of-maya")).status_code == 201


async def test_reports_are_rate_limited(client, database, emailed):
    checkout_id, _, (_, sam) = await accepted(client, database)
    url = f"/checkouts/{checkout_id}/report"
    for _ in range(10):
        assert (await client.post(url, json={"reason": "Spam"}, headers=sam)).status_code == 204
    assert (await client.post(url, json={"reason": "Spam"}, headers=sam)).status_code == 429


async def test_deleting_an_account_takes_its_reports_and_blocks(client, database, emailed):
    checkout_id, (_, maya), (_, sam) = await accepted(client, database)
    await client.post(
        f"/checkouts/{checkout_id}/report", json={"reason": "Rude", "block": True}, headers=maya
    )
    await client.request("DELETE", "/auth/me", json={"email": "sam@example.com"}, headers=sam)
    assert await database.checkout_reports.count_documents({}) == 0
    assert await database.checkout_blocks.count_documents({}) == 0


# A confirmed half-hour leaves the other checkouts' free time.


def parsed(times: list[str]) -> list[datetime]:
    return [datetime.fromisoformat(t) for t in times]


async def test_a_confirmed_half_hour_leaves_the_author_s_other_checkouts(client, database):
    _, maya = await member(client, database, "Maya")
    _, sam = await member(client, database, "Sam")
    _, ana = await member(client, database, "Ana")
    first = (await check_out(client, sam, "book-of-maya")).json()["id"]
    second = (await check_out(client, ana, "book-of-maya")).json()["id"]
    for checkout_id in (first, second):
        await client.post(f"/checkouts/{checkout_id}/accept", headers=maya)
    taken, free = slot(2), slot(2, 16)
    for checkout_id in (first, second):
        await client.put(f"/meetings/{checkout_id}/times", json={"times": iso(taken, free)}, headers=maya)
    await client.put(f"/meetings/{second}/times", json={"times": iso(taken, free)}, headers=ana)

    confirmed = await client.put(f"/meetings/{first}/confirm", json={"start": taken.isoformat()}, headers=sam)
    assert confirmed.status_code == 200

    # In Ana's checkout, that half-hour is gone from Maya's free time, for both of them.
    for viewer, key in ((ana, "their_times"), (maya, "my_times")):
        view = (await client.get(f"/meetings/{second}", headers=viewer)).json()
        assert parsed(view[key]) == [free], key
        assert parsed(view["shared_times"]) == [free]
    # And it can't be confirmed there: the board's "That time was just taken".
    clash = await client.put(f"/meetings/{second}/confirm", json={"start": taken.isoformat()}, headers=ana)
    assert (clash.status_code, clash.json()["detail"]) == (409, "That time was just taken.")

    # Once the first checkout is cancelled, the half-hour is free again.
    await client.post(f"/checkouts/{first}/cancel", headers=sam)
    view = (await client.get(f"/meetings/{second}", headers=ana)).json()
    assert parsed(view["their_times"]) == [taken, free]
    assert (
        await client.put(f"/meetings/{second}/confirm", json={"start": taken.isoformat()}, headers=ana)
    ).status_code == 200


async def test_a_reader_s_confirmed_half_hour_counts_too(client, database):
    _, maya = await member(client, database, "Maya")
    _, ana = await member(client, database, "Ana")
    _, sam = await member(client, database, "Sam")
    first = (await check_out(client, sam, "book-of-maya")).json()["id"]
    second = (await check_out(client, sam, "book-of-ana")).json()["id"]
    await client.post(f"/checkouts/{first}/accept", headers=maya)
    await client.post(f"/checkouts/{second}/accept", headers=ana)
    taken = slot(3)
    await client.put(f"/meetings/{first}/times", json={"times": iso(taken)}, headers=maya)
    await client.put(f"/meetings/{second}/times", json={"times": iso(taken)}, headers=ana)
    await client.put(f"/meetings/{first}/confirm", json={"start": taken.isoformat()}, headers=sam)
    clash = await client.put(f"/meetings/{second}/confirm", json={"start": taken.isoformat()}, headers=sam)
    assert clash.status_code == 409


# Returning, the week of thanks, and the same author again.


async def test_an_unanswered_question_returns_the_copy_7_days_after_the_meeting(client, database):
    checkout_id, _, (_, sam) = await accepted(client, database)
    await database.checkouts.update_one(
        {"_id": checkout_id}, {"$set": {"answered_at": datetime.now(UTC) - timedelta(days=9)}}
    )
    # The half-hour ended 7 days less a minute ago.
    start = datetime.now(UTC).replace(microsecond=0) - timedelta(days=7, minutes=29)
    await database.meetings.insert_one({"_id": checkout_id, "start": start})
    assert (await page(client, sam))["reading"][0]["status"] == "accepted"
    earlier = start - timedelta(minutes=2)
    await database.meetings.update_one({"_id": checkout_id}, {"$set": {"start": earlier}})
    [reading] = (await page(client, sam))["reading"]
    assert (reading["status"], reading["step"]) == ("returned", "closed")
    saved = await database.checkouts.find_one({"_id": checkout_id})
    # On time: 7 days after the half-hour ended, not when someone next looked.
    expected = earlier + timedelta(minutes=30, days=7)
    assert abs(saved["returned_at"].replace(tzinfo=UTC) - expected) < timedelta(seconds=1)


async def test_without_a_past_meet_the_conversation_reads_only_at_once(client, database):
    checkout_id, (_, maya), (_, sam) = await accepted(client, database)
    await database.checkouts.update_one(
        {"_id": checkout_id}, {"$set": {"answered_at": datetime.now(UTC) - timedelta(days=15)}}
    )
    await answer(client, maya, checkout_id, "no")
    thread = (await client.get(f"/messages/{checkout_id}", headers=sam)).json()
    assert (thread["can_write"], thread["open_until"]) == (False, None)


async def test_the_same_author_again_30_days_after_a_past_meet(client, database):
    checkout_id, _, (_, sam) = await accepted(client, database)
    await database.checkouts.update_one(
        {"_id": checkout_id}, {"$set": {"answered_at": datetime.now(UTC) - timedelta(days=15)}}
    )
    await answer(client, sam, checkout_id, "met")
    again = await check_out(client, sam, "book-of-maya")
    assert (again.status_code, again.json()["detail"]) == (409, UNAVAILABLE)
    await database.checkouts.update_one(
        {"_id": checkout_id}, {"$set": {"returned_at": datetime.now(UTC) - timedelta(days=30, minutes=1)}}
    )
    assert (await check_out(client, sam, "book-of-maya")).status_code == 201


# Whose turn it is.


def turns(items: list[dict]) -> list[tuple]:
    return [(item["turn"], item["step"]) for item in items]


async def test_whose_turn_it_is_through_a_checkout(client, database):
    _, maya = await member(client, database, "Maya")
    _, sam = await member(client, database, "Sam")
    checkout_id = (await check_out(client, sam, "book-of-maya")).json()["id"]

    # Asked: Maya answers by the expiry; Sam asked on the day he asked.
    mayas, sams = await page(client, maya), await page(client, sam)
    assert turns(mayas["lending"]) == [("yours", "answer")]
    assert mayas["lending"][0]["step_at"] == mayas["lending"][0]["expires_at"]
    assert turns(sams["reading"]) == [("theirs", "asked")]
    assert sams["reading"][0]["step_at"] == sams["reading"][0]["created_at"]
    assert (mayas["your_turn"], mayas["their_turn"], sams["your_turn"], sams["their_turn"]) == (1, 0, 0, 1)

    # Accepted: Maya shares when she's free, then Sam picks a time.
    await client.post(f"/checkouts/{checkout_id}/accept", headers=maya)
    assert turns((await page(client, maya))["lending"]) == [("yours", "share_times")]
    assert turns((await page(client, sam))["reading"]) == [("theirs", "waiting_for_times")]
    start = slot(2)
    await client.put(f"/meetings/{checkout_id}/times", json={"times": iso(start)}, headers=maya)
    assert turns((await page(client, maya))["lending"]) == [("theirs", "shared_times")]
    assert turns((await page(client, sam))["reading"]) == [("yours", "pick_time")]

    # Confirmed: nobody owes a step until it's over.
    await client.put(f"/meetings/{checkout_id}/confirm", json={"start": start.isoformat()}, headers=sam)
    mayas = await page(client, maya)
    assert turns(mayas["lending"]) == [(None, "scheduled")]
    assert datetime.fromisoformat(mayas["lending"][0]["step_at"]) == start
    assert (mayas["your_turn"], mayas["their_turn"]) == (0, 0)

    # After it: Did you meet?, both people's turn, answer by the return 7 days after the half-hour.
    past = start - timedelta(days=3)
    await database.meetings.update_one({"_id": checkout_id}, {"$set": {"start": past}})
    for headers, key in ((maya, "lending"), (sam, "reading")):
        [item] = (await page(client, headers))[key]
        assert (item["turn"], item["step"]) == ("yours", "did_you_meet")
        assert datetime.fromisoformat(item["step_at"]) == past + timedelta(minutes=30, days=7)

    # "Not yet" reopens the time for Sam: he picks again from Maya's free time.
    await answer(client, sam, checkout_id, "not_yet")
    assert turns((await page(client, sam))["reading"]) == [("yours", "pick_time")]
    assert turns((await page(client, maya))["lending"]) == [("yours", "did_you_meet")]

    # Over: a Past meet for Sam; Maya's list drops it into Past meets.
    await answer(client, sam, checkout_id, "met")
    assert turns((await page(client, sam))["reading"]) == [(None, "past_meet")]
    assert (await page(client, maya))["lending"] == []


async def test_declined_and_cancelled_are_closed(client, database):
    _, maya = await member(client, database, "Maya")
    _, sam = await member(client, database, "Sam")
    await member(client, database, "Ana")
    declined = (await check_out(client, sam, "book-of-maya")).json()["id"]
    await client.post(f"/checkouts/{declined}/decline", headers=maya)
    cancelled = (await check_out(client, sam, "book-of-ana")).json()["id"]
    await client.post(f"/checkouts/{cancelled}/cancel", headers=sam)
    assert turns((await page(client, sam))["reading"]) == [(None, "closed"), (None, "closed")]
    # Before the yes, the author doesn't keep closed checkouts.
    assert (await page(client, maya))["lending"] == []


# Removing from your own index.


async def test_removing_a_closed_checkout_hides_it_for_you_only(client, database, emailed):
    checkout_id, (_, maya), (_, sam) = await accepted(client, database)
    open_one = await client.post(f"/checkouts/{checkout_id}/hide", headers=sam)
    assert open_one.status_code == 409  # an open checkout can't be removed
    await client.post(f"/checkouts/{checkout_id}/cancel", headers=sam)
    assert (await client.post(f"/checkouts/{checkout_id}/hide", headers=sam)).status_code == 204
    assert (await page(client, sam))["reading"] == []
    assert len((await page(client, maya))["lending"]) == 1
    _, ana = await member(client, database, "Ana")
    assert (await client.post(f"/checkouts/{checkout_id}/hide", headers=ana)).status_code == 404


async def test_removing_a_past_meet_hides_it_from_your_list_only(client, database):
    checkout_id, (_, maya), (sam_id, sam) = await accepted(client, database)
    await database.checkouts.update_one(
        {"_id": checkout_id}, {"$set": {"answered_at": datetime.now(UTC) - timedelta(days=15)}}
    )
    await answer(client, sam, checkout_id, "met")
    # Past meets covers both sides.
    assert [m["you_were"] for m in (await client.get("/checkouts/past-meets", headers=sam)).json()] == [
        "reader"
    ]
    assert [m["you_were"] for m in (await client.get("/checkouts/past-meets", headers=maya)).json()] == [
        "author"
    ]

    assert (await client.post(f"/checkouts/{checkout_id}/hide", headers=sam)).status_code == 204
    assert (await client.get("/checkouts/past-meets", headers=sam)).json() == []
    assert len((await client.get("/checkouts/past-meets", headers=maya)).json()) == 1
    # Still a Past meet underneath, for recommendations and the 30-day rule.
    from trove.checkouts.service import past_meets

    assert len(await past_meets(database, sam_id)) == 1
    assert (await check_out(client, sam, "book-of-maya")).status_code == 409
