"""Checkouts v2 (Josef, 2026-12-07): cancelling after the yes, Report a problem and blocks, a confirmed half-hour
leaving the other checkouts' free time, the 7-day return and week of thanks, checking out the same author again,
whose turn it is, and removing closed checkouts and Past meets from your own index."""

from datetime import UTC, datetime, timedelta

import pytest

from tests.test_checkouts import check_out, member
from tests.test_meetings import iso, slot
from trove.checkouts import router as checkouts_router
from trove.checkouts.service import fully_checked_out

UNAVAILABLE = "This book isn\u2019t available right now."


@pytest.fixture(autouse=True)
def quiet_checkout_emails(monkeypatch):
    async def nothing(database, **details):
        return None

    monkeypatch.setattr(checkouts_router, "notify_checkout_requested", nothing)
    monkeypatch.setattr(checkouts_router, "notify_checkout_accepted", nothing)


@pytest.fixture
def emailed(monkeypatch):
    """The cancelled-meeting and closed-checkout emails the checkouts router sends: (kind, recipient)."""
    calls = []

    async def cancelled(database, **details):
        calls.append(("meeting_cancelled", details["recipient_id"]))

    async def closed(database, **details):
        calls.append(("closed", details["recipient_id"]))

    monkeypatch.setattr(checkouts_router, "notify_meeting_cancelled", cancelled)
    monkeypatch.setattr(checkouts_router, "notify_checkout_closed", closed)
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
    checkout_id, (maya_id, maya), (sam_id, sam) = await accepted(client, database)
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
    # Meeting cancelled (board E3, E4): Check out again at once.
    assert (reading["ended"], reading["can_check_out_again"]) == ("meeting_cancelled", True)
    # The author sees it closed until she removes it.
    [lending] = (await page(client, maya))["lending"]
    assert (lending["status"], lending["cancelled_by"], lending["ended"]) == (
        "closed",
        "you" if who == "author" else "them",
        "meeting_cancelled",
    )

    # The line, then the note (board E3); the conversation stays open 7 days.
    thread = (await client.get(f"/messages/{checkout_id}", headers=other)).json()
    assert [(m["kind"], m["text"]) for m in thread["messages"][2:]] == [
        ("note", f"{'Sam' if who == 'reader' else 'Maya'} Lee cancelled the meeting."),
        ("message", "Something came up, sorry."),
    ]
    assert thread["messages"][2]["event"]["kind"] == "meeting_cancelled"
    assert thread["can_write"] is True
    until = datetime.fromisoformat(thread["open_until"])
    assert abs(until - (datetime.now(UTC) + timedelta(days=7))) < timedelta(minutes=1)
    assert (
        await client.post(f"/messages/{checkout_id}", json={"text": "No problem."}, headers=other)
    ).status_code == 201
    # The other person gets the cancelled-meeting email.
    assert emailed == [("meeting_cancelled", maya_id if who == "reader" else sam_id)]
    # No meeting to arrange any more.
    assert (await client.get(f"/meetings/{checkout_id}", headers=other)).status_code == 404
    # Only once.
    assert (await client.post(f"/checkouts/{checkout_id}/cancel", headers=other)).status_code == 409


async def test_cancelling_needs_no_note(client, database, emailed):
    checkout_id, _, (_, sam) = await accepted(client, database)
    assert (await client.post(f"/checkouts/{checkout_id}/cancel", headers=sam)).status_code == 204
    thread = (await client.get(f"/messages/{checkout_id}", headers=sam)).json()
    assert [m["kind"] for m in thread["messages"]] == ["checkout_note", "note", "note"]


async def test_the_note_is_a_message_s_length(client, database, emailed):
    checkout_id, _, (_, sam) = await accepted(client, database)
    long = await client.post(f"/checkouts/{checkout_id}/cancel", json={"note": "x" * 1001}, headers=sam)
    assert long.status_code == 422


async def test_only_its_two_people_can_cancel(client, database, emailed):
    checkout_id, _, _ = await accepted(client, database)
    _, ana = await member(client, database, "Ana")
    assert (await client.post(f"/checkouts/{checkout_id}/cancel", headers=ana)).status_code == 404


async def test_after_a_cancelled_meeting_the_reader_can_check_out_again_at_once(client, database, emailed):
    checkout_id, (_, maya), (_, sam) = await accepted(client, database)
    await client.post(f"/checkouts/{checkout_id}/cancel", headers=maya)
    assert (await check_out(client, sam, "book-of-maya")).status_code == 201


# Report a problem.


async def test_a_report_is_stored_for_the_team_only(client, database, emailed):
    checkout_id, (maya_id, maya), (sam_id, sam) = await accepted(client, database)
    response = await client.post(
        f"/checkouts/{checkout_id}/report",
        json={"reason": "uncomfortable", "details": "He kept asking for a job."},
        headers=maya,
    )
    assert response.status_code == 204
    [saved] = await database.checkout_reports.find().to_list()
    assert (saved["reporter_id"], saved["reporter_role"], saved["other_id"], saved["reason"]) == (
        maya_id,
        "author",
        sam_id,
        "uncomfortable",
    )
    assert saved["details"] == "He kept asking for a job." and saved["blocked"] is False
    # A report alone leaves the meeting as it is, and Sam can't tell.
    [reading] = (await page(client, sam))["reading"]
    assert (reading["status"], reading["ended"]) == ("accepted", None)
    thread = (await client.get(f"/messages/{checkout_id}", headers=sam)).json()
    assert [m["kind"] for m in thread["messages"]] == ["checkout_note", "note"]
    assert thread["can_write"] is True
    assert emailed == []


async def test_a_report_with_cancel_closes_it_for_both_at_once(client, database, emailed):
    checkout_id, (maya_id, maya), (_, sam) = await accepted(client, database)
    response = await client.post(
        f"/checkouts/{checkout_id}/report",
        json={"reason": "didnt_come", "details": "Private words.", "cancel": True},
        headers=sam,
    )
    assert response.status_code == 204
    assert await fully_checked_out(database, [{"_id": "book-of-maya", "copies": 1}]) == set()
    # Board E8: Closed, and only the reporter sees why.
    [reading] = (await page(client, sam))["reading"]
    assert (reading["ended"], reading["you_reported"], reading["can_check_out_again"]) == (
        "closed",
        True,
        False,
    )
    [lending] = (await page(client, maya))["lending"]
    assert (lending["ended"], lending["you_reported"]) == ("closed", False)
    sams = (await client.get(f"/messages/{checkout_id}", headers=sam)).json()
    mayas = (await client.get(f"/messages/{checkout_id}", headers=maya)).json()
    assert sams["messages"][-1]["text"] == "You reported a problem. The conversation is closed."
    assert [m["kind"] for m in mayas["messages"]] == ["checkout_note", "note"]
    texts = " ".join(m["text"] for m in [*sams["messages"], *mayas["messages"]])
    assert "Private words" not in texts
    assert (sams["can_write"], mayas["can_write"], mayas["open_until"]) == (False, False, None)
    # Maya is told it closed, never why.
    assert emailed == [("closed", maya_id)]
    # Neither can check out the other's book again.
    assert (await check_out(client, sam, "book-of-maya")).json()["detail"] == UNAVAILABLE
    assert (await check_out(client, maya, "book-of-sam")).json()["detail"] == UNAVAILABLE


async def test_after_a_report_alone_neither_can_check_out_the_other(client, database, emailed):
    checkout_id, (_, maya), (_, sam) = await accepted(client, database)
    await client.post(f"/checkouts/{checkout_id}/report", json={"reason": "selling"}, headers=maya)
    await client.post(f"/checkouts/{checkout_id}/cancel", headers=sam)
    # The cancelled meeting would allow it at once; the report doesn't, and Sam isn't offered it.
    assert (await page(client, sam))["reading"][0]["can_check_out_again"] is False
    assert (await check_out(client, sam, "book-of-maya")).json()["detail"] == UNAVAILABLE
    assert (await check_out(client, maya, "book-of-sam")).json()["detail"] == UNAVAILABLE


async def test_reporting_after_the_reading_and_bad_reports(client, database, emailed):
    checkout_id, (_, maya), (_, sam) = await accepted(client, database)
    await database.checkouts.update_one(
        {"_id": checkout_id}, {"$set": {"answered_at": datetime.now(UTC) - timedelta(days=15)}}
    )
    await answer(client, sam, checkout_id, "no")
    # "No" closes it with a quiet Report a problem; the conversation is open for 7 days.
    url = f"/checkouts/{checkout_id}/report"
    assert (await client.post(url, json={"reason": "didnt_come"}, headers=sam)).status_code == 204
    assert (await client.get(f"/messages/{checkout_id}", headers=maya)).json()["can_write"] is True
    # With cancel, a reading that's over keeps its end, and its conversation closes at once.
    assert (
        await client.post(url, json={"reason": "didnt_come", "cancel": True}, headers=sam)
    ).status_code == 204
    [reading] = (await page(client, sam))["reading"]
    assert (reading["ended"], reading["you_reported"]) == ("didnt_meet", True)
    assert (await client.get(f"/messages/{checkout_id}", headers=maya)).json()["can_write"] is False
    # A reason from the list is needed; only the two of them.
    assert (await client.post(url, json={"reason": "Rude"}, headers=sam)).status_code == 422
    _, ana = await member(client, database, "Ana")
    assert (await client.post(url, json={"reason": "other"}, headers=ana)).status_code == 404


async def test_an_author_can_block_a_reader_from_her_book(client, database, emailed):
    checkout_id, (maya_id, maya), (sam_id, sam) = await accepted(client, database)
    # Readers can't block.
    by_reader = await client.post(
        f"/checkouts/{checkout_id}/report", json={"reason": "other", "block": True}, headers=sam
    )
    assert by_reader.status_code == 422
    assert await database.checkout_reports.count_documents({}) == 0

    response = await client.post(
        f"/checkouts/{checkout_id}/report", json={"reason": "uncomfortable", "block": True}, headers=maya
    )
    assert response.status_code == 204
    assert await database.checkout_blocks.count_documents({"author_id": maya_id, "reader_id": sam_id}) == 1
    # A block closes it at once, and Sam sees what any turned-away reader sees (board E8), with no email.
    [reading] = (await page(client, sam))["reading"]
    assert (reading["ended"], reading["you_reported"], reading["can_check_out_again"]) == (
        "unavailable",
        False,
        False,
    )
    assert (await page(client, maya))["lending"][0]["ended"] == "closed"
    assert emailed == []
    await database.checkouts.update_one(
        {"_id": checkout_id}, {"$set": {"closed_at": datetime.now(UTC) - timedelta(days=60)}}
    )
    again = await check_out(client, sam, "book-of-maya")
    assert (again.status_code, again.json()["detail"]) == (409, UNAVAILABLE)
    # Only between the two: Sam can still check out others, and others can check out Maya's.
    _, ana = await member(client, database, "Ana")
    assert (await check_out(client, sam, "book-of-ana")).status_code == 201
    assert (await check_out(client, ana, "book-of-maya")).status_code == 201


async def test_an_author_can_block_from_the_request(client, database, emailed):
    _, maya = await member(client, database, "Maya")
    _, sam = await member(client, database, "Sam")
    checkout_id = (await check_out(client, sam, "book-of-maya")).json()["id"]
    response = await client.post(
        f"/checkouts/{checkout_id}/report", json={"reason": "selling", "block": True}, headers=maya
    )
    assert response.status_code == 204
    [reading] = (await page(client, sam))["reading"]
    assert (reading["ended"], reading["status"]) == ("unavailable", "unavailable")
    assert (await client.get(f"/messages/{checkout_id}", headers=sam)).json()["can_write"] is False


async def test_reports_are_rate_limited(client, database, emailed):
    checkout_id, _, (_, sam) = await accepted(client, database)
    url = f"/checkouts/{checkout_id}/report"
    for _ in range(10):
        assert (await client.post(url, json={"reason": "other"}, headers=sam)).status_code == 204
    assert (await client.post(url, json={"reason": "other"}, headers=sam)).status_code == 429


async def test_deleting_an_account_takes_its_reports_and_blocks(client, database, emailed):
    checkout_id, (_, maya), (_, sam) = await accepted(client, database)
    await client.post(
        f"/checkouts/{checkout_id}/report", json={"reason": "other", "block": True}, headers=maya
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
    await database.meetings.update_one({"_id": checkout_id}, {"$set": {"start": start}}, upsert=True)
    assert (await page(client, sam))["reading"][0]["status"] == "accepted"
    earlier = start - timedelta(minutes=2)
    await database.meetings.update_one({"_id": checkout_id}, {"$set": {"start": earlier}})
    [reading] = (await page(client, sam))["reading"]
    assert (reading["status"], reading["step"]) == ("returned", "closed")
    saved = await database.checkouts.find_one({"_id": checkout_id})
    # On time: 7 days after the half-hour ended, not when someone next looked.
    expected = earlier + timedelta(minutes=30, days=7)
    assert abs(saved["returned_at"].replace(tzinfo=UTC) - expected) < timedelta(seconds=1)


async def test_after_no_the_conversation_stays_open_7_days(client, database):
    checkout_id, (_, maya), (_, sam) = await accepted(client, database)
    await database.checkouts.update_one(
        {"_id": checkout_id}, {"$set": {"answered_at": datetime.now(UTC) - timedelta(days=15)}}
    )
    await answer(client, maya, checkout_id, "no")
    thread = (await client.get(f"/messages/{checkout_id}", headers=sam)).json()
    assert thread["can_write"] is True
    await database.checkouts.update_one(
        {"_id": checkout_id}, {"$set": {"returned_at": datetime.now(UTC) - timedelta(days=7, minutes=1)}}
    )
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
    _, ana = await member(client, database, "Ana")
    declined = (await check_out(client, sam, "book-of-maya")).json()["id"]
    await client.post(f"/checkouts/{declined}/decline", headers=maya)
    cancelled = (await check_out(client, sam, "book-of-ana")).json()["id"]
    await client.post(f"/checkouts/{cancelled}/cancel", headers=sam)
    assert turns((await page(client, sam))["reading"]) == [(None, "closed"), (None, "closed")]
    # A decline isn't kept on the author's index; a reader's cancel is (board A7).
    assert (await page(client, maya))["lending"] == []
    [cancelled_one] = (await page(client, ana))["lending"]
    assert (cancelled_one["status"], cancelled_one["ended"]) == ("closed", "checkout_cancelled")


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


async def test_each_side_s_list_carries_the_checked_out_book_s_cover(client, database):
    _, (_, maya), (_, sam) = await accepted(client, database)
    await database.books.update_one({"_id": "book-of-maya"}, {"$set": {"design": "cover-7"}})
    assert (await page(client, sam))["reading"][0]["book_design"] == "cover-7"
    assert (await page(client, maya))["lending"][0]["book_design"] == "cover-7"
