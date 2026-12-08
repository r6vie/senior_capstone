"""The ends table of the final checkout design (brief 2026-12-07, §4; ends.py): each way a checkout ends, the line
it leaves in the conversation, how long the conversation stays open, and when the reader can check out the book
again. Plus each timer, Check out again continuing the same conversation, and what opens a checkout's page."""

from datetime import UTC, datetime, timedelta

import pytest

from tests.test_checkouts import check_out, member
from tests.test_free_time import pick, share, spans, stretch
from tests.test_meetings import slot
from trove.checkouts import router as checkouts_router

UNAVAILABLE = "This book isn\u2019t available right now."


@pytest.fixture(autouse=True)
def quiet_checkout_emails(monkeypatch):
    async def nothing(database, **details):
        return None

    for name in (
        "notify_checkout_requested",
        "notify_checkout_accepted",
        "notify_meeting_cancelled",
        "notify_checkout_closed",
    ):
        monkeypatch.setattr(checkouts_router, name, nothing)


async def pair(client, database):
    maya_id, maya = await member(client, database, "Maya")
    sam_id, sam = await member(client, database, "Sam")
    return (maya_id, maya), (sam_id, sam)


async def asked(client, sam, card="Our line backs up."):
    return (await check_out(client, sam, "book-of-maya", card=card)).json()["id"]


async def reading_of(client, sam) -> dict:
    return (await client.get("/checkouts", headers=sam)).json()["reading"][0]


async def lines(client, headers, checkout_id) -> list[tuple[str, str]]:
    thread = (await client.get(f"/messages/{checkout_id}", headers=headers)).json()
    return [(m["event"]["kind"], m["text"]) for m in thread["messages"] if m["event"]]


async def thread_of(client, headers, checkout_id) -> dict:
    return (await client.get(f"/messages/{checkout_id}", headers=headers)).json()


async def over(database, checkout_id):
    """The meeting time is long past, so "Did you meet?" is asked."""
    await database.checkouts.update_one(
        {"_id": checkout_id}, {"$set": {"answered_at": datetime.now(UTC) - timedelta(days=15)}}
    )


async def answer(client, headers, checkout_id, value):
    return await client.post(f"/checkouts/{checkout_id}/met", json={"answer": value}, headers=headers)


# Each row of the table.


async def test_reader_cancels_before_the_yes(client, database):
    (_, maya), (_, sam) = await pair(client, database)
    checkout_id = await asked(client, sam)
    assert (await client.post(f"/checkouts/{checkout_id}/cancel", headers=sam)).status_code == 204
    # "You cancelled the checkout." for her; Maya's screen words it "Sam Lee cancelled the checkout."
    assert await lines(client, maya, checkout_id) == [
        ("checkout_cancelled", "Sam Lee cancelled the checkout.")
    ]
    for headers in (sam, maya):
        thread = await thread_of(client, headers, checkout_id)
        assert (thread["can_write"], thread["open_until"]) == (False, None)
    reading = await reading_of(client, sam)
    assert (reading["ended"], reading["can_check_out_again"]) == ("checkout_cancelled", True)
    # Kept on Maya's index (board A7).
    assert (await client.get("/checkouts", headers=maya)).json()["lending"][0][
        "ended"
    ] == "checkout_cancelled"
    assert (await check_out(client, sam, "book-of-maya")).status_code == 201


@pytest.mark.parametrize("how", ["declined", "lapsed"])
async def test_declined_or_lapsed_read_the_same(client, database, how):
    (_, maya), (_, sam) = await pair(client, database)
    checkout_id = await asked(client, sam)
    if how == "declined":
        await client.post(f"/checkouts/{checkout_id}/decline", headers=maya)
    else:
        await database.checkouts.update_one(
            {"_id": checkout_id}, {"$set": {"expires_at": datetime.now(UTC) - timedelta(minutes=1)}}
        )
    reading = await reading_of(client, sam)
    assert (reading["status"], reading["ended"], reading["can_check_out_again"]) == (
        "unavailable",
        "unavailable",
        False,
    )
    # No line, and the conversation closes at once.
    assert await lines(client, sam, checkout_id) == []
    assert (await thread_of(client, sam, checkout_id))["can_write"] is False
    assert (await check_out(client, sam, "book-of-maya")).json()["detail"] == UNAVAILABLE
    # Check out again after 30 days, with no countdown before.
    when = "closed_at" if how == "declined" else "expires_at"
    await database.checkouts.update_one(
        {"_id": checkout_id}, {"$set": {when: datetime.now(UTC) - timedelta(days=30, minutes=1)}}
    )
    if how == "lapsed":
        await database.checkouts.update_one(
            {"_id": checkout_id}, {"$set": {"closed_at": datetime.now(UTC) - timedelta(days=30, minutes=1)}}
        )
    assert (await reading_of(client, sam))["can_check_out_again"] is True
    assert (await check_out(client, sam, "book-of-maya")).status_code == 201


async def test_did_you_meet_no(client, database):
    (_, maya), (_, sam) = await pair(client, database)
    checkout_id = await asked(client, sam)
    await client.post(f"/checkouts/{checkout_id}/accept", headers=maya)
    await over(database, checkout_id)
    await answer(client, sam, checkout_id, "no")
    # A private line (board F3): Maya never sees Sam's answer.
    assert (await lines(client, sam, checkout_id))[-1] == (
        "said_didnt_meet",
        "You said you didn\u2019t meet.",
    )
    assert ("said_didnt_meet", "You said you didn\u2019t meet.") not in await lines(client, maya, checkout_id)
    thread = await thread_of(client, maya, checkout_id)
    assert thread["can_write"] is True and thread["open_until"]
    reading = await reading_of(client, sam)
    assert (reading["ended"], reading["can_check_out_again"]) == ("didnt_meet", True)
    assert (await check_out(client, sam, "book-of-maya")).status_code == 201


async def test_both_met(client, database):
    (_, maya), (_, sam) = await pair(client, database)
    checkout_id = await asked(client, sam)
    await client.post(f"/checkouts/{checkout_id}/accept", headers=maya)
    await over(database, checkout_id)
    await answer(client, sam, checkout_id, "met")
    assert (await lines(client, sam, checkout_id))[-1] == ("said_met", "You said you met.")
    assert [kind for kind, _ in await lines(client, maya, checkout_id)] == ["said_yes"]
    await answer(client, maya, checkout_id, "met")
    # Board F4: "You both said you met.", for both.
    for headers in (sam, maya):
        assert (await lines(client, headers, checkout_id))[-1] == ("both_met", "You both said you met.")
        thread = await thread_of(client, headers, checkout_id)
        assert thread["can_write"] is True
    reading = await reading_of(client, sam)
    assert (reading["ended"], reading["step"], reading["can_check_out_again"]) == ("met", "past_meet", False)
    assert (await check_out(client, sam, "book-of-maya")).json()["detail"] == UNAVAILABLE


async def test_not_yet_is_private_and_reopens_the_time(client, database):
    (_, maya), (_, sam) = await pair(client, database)
    checkout_id = await asked(client, sam)
    await client.post(f"/checkouts/{checkout_id}/accept", headers=maya)
    thursday = slot(3, 16)
    await share(client, maya, checkout_id, stretch(thursday, 2))
    await pick(client, sam, checkout_id, thursday)
    await database.meetings.update_one(
        {"_id": checkout_id}, {"$set": {"start": datetime.now(UTC) - timedelta(hours=2)}}
    )
    assert (await reading_of(client, sam))["step"] == "did_you_meet"
    await answer(client, sam, checkout_id, "not_yet")
    assert (await lines(client, sam, checkout_id))[-1] == (
        "said_not_yet",
        "You said you haven\u2019t met yet.",
    )
    assert "said_not_yet" not in [kind for kind, _ in await lines(client, maya, checkout_id)]
    # Board F2: Sam picks a new time from Maya's free time; once that's over, he's asked again.
    reading = await reading_of(client, sam)
    assert (reading["step"], reading["did_you_meet"]) == ("pick_time", None)
    assert (await pick(client, sam, checkout_id, thursday + timedelta(minutes=30))).status_code == 200
    assert (await reading_of(client, sam))["step"] == "scheduled"
    # Time passes: he said Not yet an hour ago, and the new half-hour has just ended.
    stored = await database.checkouts.find_one({"_id": checkout_id})
    for person in stored["answers"]:
        await database.checkouts.update_one(
            {"_id": checkout_id}, {"$set": {f"answers.{person}.at": datetime.now(UTC) - timedelta(hours=1)}}
        )
    await database.meetings.update_one(
        {"_id": checkout_id}, {"$set": {"start": datetime.now(UTC) - timedelta(minutes=31)}}
    )
    assert (await reading_of(client, sam))["step"] == "did_you_meet"


async def test_account_deleted_leaves_one_line_with_the_name(client, database):
    (_, maya), (_, sam) = await pair(client, database)
    checkout_id = await asked(client, sam)
    await client.request("DELETE", "/auth/me", json={"email": "sam@example.com"}, headers=sam)
    page = (await client.get("/checkouts", headers=maya)).json()
    assert page["lending"] == []
    [notice] = page["closed"]
    assert (notice["id"], notice["other_name"], notice["you_were"]) == (checkout_id, "Sam Lee", "author")
    assert (await client.get(f"/checkouts/{checkout_id}", headers=maya)).status_code == 404
    assert (await client.get(f"/messages/{checkout_id}", headers=maya)).status_code == 404


# Timers. Each runs lazily, before reads, on the time it should have happened.


async def test_the_conversation_reads_only_7_days_after_a_cancelled_meeting(client, database):
    (_, maya), (_, sam) = await pair(client, database)
    checkout_id = await asked(client, sam)
    await client.post(f"/checkouts/{checkout_id}/accept", headers=maya)
    await client.post(f"/checkouts/{checkout_id}/cancel", headers=maya)
    assert (await thread_of(client, sam, checkout_id))["can_write"] is True
    await database.checkouts.update_one(
        {"_id": checkout_id}, {"$set": {"closed_at": datetime.now(UTC) - timedelta(days=7, minutes=1)}}
    )
    thread = await thread_of(client, sam, checkout_id)
    assert (thread["can_write"], thread["open_until"]) == (False, None)
    refused = await client.post(f"/messages/{checkout_id}", json={"text": "Hi"}, headers=sam)
    assert refused.status_code == 409


# Check out again: the same page and conversation, under a New checkout rule (board F7).


async def test_check_out_again_continues_the_same_conversation(client, database):
    (_, maya), (_, sam) = await pair(client, database)
    first = await asked(client, sam, card="First note.")
    await client.post(f"/checkouts/{first}/accept", headers=maya)
    await client.post(f"/messages/{first}", json={"text": "See you Thursday."}, headers=maya)
    await client.post(f"/checkouts/{first}/cancel", headers=sam)

    # Check out on the book opens the earlier checkout's page, and a new one can start.
    opening = (await client.get("/checkouts/for-book/book-of-maya", headers=sam)).json()
    assert opening == {"checkout_id": first, "open": False, "refused": None}

    second = await asked(client, sam, card="Second note.")
    thread = await thread_of(client, maya, first)
    assert thread["checkout_id"] == second
    assert [(m["kind"], m["text"]) for m in thread["messages"] if m["kind"] != "note"] == [
        ("checkout_note", "First note."),
        ("message", "See you Thursday."),
        ("new_checkout", "New checkout"),
        ("checkout_note", "Second note."),
    ]
    # Either id opens the same conversation and the same page, at its newest checkout.
    assert (await thread_of(client, sam, second))["messages"] == (await thread_of(client, sam, first))[
        "messages"
    ]
    page = (await client.get(f"/checkouts/{first}", headers=sam)).json()
    assert (page["you_are"], page["reading"]["id"], page["reading"]["status"]) == (
        "reader",
        second,
        "waiting",
    )
    assert (await client.get(f"/checkouts/{first}", headers=maya)).json()["lending"]["id"] == second
    # The index shows the conversation once.
    assert [item["id"] for item in (await client.get("/checkouts", headers=sam)).json()["reading"]] == [
        second
    ]
    # Writing through the old id goes to the new checkout; Maya can't write until she says yes.
    assert (
        await client.post(f"/messages/{first}", json={"text": "Also this."}, headers=sam)
    ).status_code == 201
    assert (await client.post(f"/messages/{first}", json={"text": "Hm"}, headers=maya)).status_code == 409
    assert await database.messages.find_one({"text": "Also this."}, {"checkout_id": 1}) == {
        "_id": (await database.messages.find_one({"text": "Also this."}))["_id"],
        "checkout_id": second,
    }
    # The open one: Check out on the book now just opens it.
    opening = (await client.get("/checkouts/for-book/book-of-maya", headers=sam)).json()
    assert opening == {"checkout_id": second, "open": True, "refused": None}


async def test_check_out_on_a_book_says_why_a_new_one_cant_start(client, database):
    (_, maya), (_, sam) = await pair(client, database)
    assert (await client.get("/checkouts/for-book/book-of-maya", headers=sam)).json() == {
        "checkout_id": None,
        "open": False,
        "refused": None,
    }
    others = []
    for name in ("Ana", "Bo", "Cy"):
        others.append((name, (await member(client, database, name))[1]))
        await check_out(client, sam, f"book-of-{name.lower()}")
    assert (await client.get("/checkouts/for-book/book-of-maya", headers=sam)).json()["refused"] == "too_many"
    # Ana's own checkout of Maya's book was declined: not available, as on the board's S6.
    ana = next(headers for name, headers in others if name == "Ana")
    await client.post(f"/checkouts/{await asked(client, ana)}/decline", headers=maya)
    assert (await client.get("/checkouts/for-book/book-of-maya", headers=ana)).json()[
        "refused"
    ] == "unavailable"
    assert (await client.get("/checkouts/for-book/book-of-sam", headers=sam)).status_code == 409
    assert (await client.get("/checkouts/for-book/no-such-book", headers=sam)).status_code == 404


async def test_a_checkout_page_is_only_for_its_two_people(client, database):
    (_, maya), (_, sam) = await pair(client, database)
    checkout_id = await asked(client, sam)
    page = (await client.get(f"/checkouts/{checkout_id}", headers=maya)).json()
    assert (page["you_are"], page["lending"]["step"], page["reading"]) == ("author", "answer", None)
    _, ana = await member(client, database, "Ana")
    assert (await client.get(f"/checkouts/{checkout_id}", headers=ana)).status_code == 404


# The yes, free time shared across the author's checkouts, the calendar and the next reading.


async def test_say_yes_and_send_these(client, database):
    (_, maya), (_, sam) = await pair(client, database)
    checkout_id = await asked(client, sam)
    tuesday = slot(2, 10)
    response = await client.post(
        f"/checkouts/{checkout_id}/accept", json={"stretches": [stretch(tuesday, 2)]}, headers=maya
    )
    assert response.status_code == 200
    # One line for both: "Ingrid said yes and shared when she's free." (board B1).
    assert [kind for kind, _ in await lines(client, sam, checkout_id)] == ["said_yes"]
    view = (await client.get(f"/meetings/{checkout_id}", headers=sam)).json()
    assert spans(view["their_free_time"]) == [(tuesday, tuesday + timedelta(hours=2))]
    assert (await reading_of(client, sam))["step"] == "pick_time"


async def test_the_author_s_free_time_is_hers_across_checkouts(client, database):
    (_, maya), (_, sam) = await pair(client, database)
    _, ana = await member(client, database, "Ana")
    first = await asked(client, sam)
    second = (await check_out(client, ana, "book-of-maya")).json()["id"]
    thursday = slot(3, 16)
    await client.post(f"/checkouts/{first}/accept", json={"stretches": [stretch(thursday, 2)]}, headers=maya)
    # Her yes to Ana needs no painting: her free time is already there.
    await client.post(f"/checkouts/{second}/accept", headers=maya)
    view = (await client.get(f"/meetings/{second}", headers=ana)).json()
    assert spans(view["their_free_time"]) == [(thursday, thursday + timedelta(hours=2))]

    # Ana picks; Maya repaints without that half-hour from Sam's page: Ana's time is off, with a line there.
    await pick(client, ana, second, thursday)
    await share(client, maya, first, stretch(thursday + timedelta(hours=1), 1))
    assert (await client.get(f"/meetings/{second}", headers=ana)).json()["start"] is None
    kind, _ = (await lines(client, ana, second))[-1]
    assert kind == "free_time_changed"
    thread = await thread_of(client, ana, second)
    assert datetime.fromisoformat(thread["messages"][-1]["event"]["at"]) == thursday
    # Deleting her account takes her free time.
    await client.request("DELETE", "/auth/me", json={"email": "maya@example.com"}, headers=maya)
    assert await database.free_time.count_documents({}) == 0


async def test_update_my_calendar_after_a_change(client, database):
    (_, maya), (_, sam) = await pair(client, database)
    checkout_id = await asked(client, sam)
    thursday = slot(3, 16)
    await client.post(
        f"/checkouts/{checkout_id}/accept", json={"stretches": [stretch(thursday, 2)]}, headers=maya
    )
    await pick(client, sam, checkout_id, thursday)
    assert (await reading_of(client, sam))["calendar_stale"] is False
    assert (await client.get(f"/meetings/{checkout_id}/invite.ics", headers=sam)).status_code == 200
    await pick(client, sam, checkout_id, thursday + timedelta(minutes=30))
    assert (await reading_of(client, sam))["calendar_stale"] is True
    assert (await client.get(f"/meetings/{checkout_id}", headers=sam)).json()["calendar_stale"] is True
    # Maya never downloaded one, so she has nothing to update.
    assert (await client.get("/checkouts", headers=maya)).json()["lending"][0]["calendar_stale"] is False
    await client.get(f"/meetings/{checkout_id}/invite.ics", headers=sam)
    assert (await reading_of(client, sam))["calendar_stale"] is False
    # Once it ends, the end card still knows when it was ("It was Thursday, December 10").
    await client.post(f"/checkouts/{checkout_id}/cancel", headers=maya)
    reading = await reading_of(client, sam)
    assert reading["meeting_start"] is None
    assert datetime.fromisoformat(reading["meeting_was"]) == thursday + timedelta(minutes=30)


async def test_the_next_reading_leads_the_index(client, database):
    (_, maya), (_, sam) = await pair(client, database)
    _, ana = await member(client, database, "Ana")
    assert (await client.get("/checkouts", headers=sam)).json()["next_reading"] is None
    later, sooner = await asked(client, sam), (await check_out(client, sam, "book-of-ana")).json()["id"]
    thursday, tuesday = slot(3, 16), slot(2, 10)
    await client.post(f"/checkouts/{later}/accept", json={"stretches": [stretch(thursday, 1)]}, headers=maya)
    await client.post(f"/checkouts/{sooner}/accept", json={"stretches": [stretch(tuesday, 1)]}, headers=ana)
    await pick(client, sam, later, thursday)
    assert (await client.get("/checkouts", headers=sam)).json()["next_reading"] == later
    await pick(client, sam, sooner, tuesday)
    await client.put(
        f"/meetings/{sooner}/details",
        json={"video_link": "https://meet.google.com/abc-defg-hij"},
        headers=ana,
    )
    page = (await client.get("/checkouts", headers=sam)).json()
    assert page["next_reading"] == sooner
    hero = next(item for item in page["reading"] if item["id"] == sooner)
    assert hero["meeting_link"] == "https://meet.google.com/abc-defg-hij"


# Undoing a block (Josef, 2026-12-07): the usual rules again, including the 30-day rule.


async def blocked(client, database):
    (maya_id, maya), (sam_id, sam) = await pair(client, database)
    checkout_id = await asked(client, sam)
    await client.post(f"/checkouts/{checkout_id}/accept", headers=maya)
    await client.post(
        f"/checkouts/{checkout_id}/report", json={"reason": "uncomfortable", "block": True}, headers=maya
    )
    return checkout_id, (maya_id, maya), (sam_id, sam)


async def test_an_author_can_undo_her_block(client, database):
    checkout_id, (_, maya), (_, sam) = await blocked(client, database)
    lending = (await client.get("/checkouts", headers=maya)).json()["lending"][0]
    assert lending["can_unblock"] is True
    assert (await client.post(f"/checkouts/{checkout_id}/unblock", headers=maya)).status_code == 204
    assert await database.checkout_blocks.count_documents({}) == 0
    assert (await client.get("/checkouts", headers=maya)).json()["lending"][0]["can_unblock"] is False
    # Sam still reads it as not available, and the conversation stays closed.
    reading = await reading_of(client, sam)
    assert (reading["ended"], reading["can_check_out_again"]) == ("unavailable", False)
    assert (await thread_of(client, sam, checkout_id))["can_write"] is False
    # The 30-day rule, counted from when it closed.
    assert (await check_out(client, sam, "book-of-maya")).json()["detail"] == UNAVAILABLE
    await database.checkouts.update_one(
        {"_id": checkout_id}, {"$set": {"closed_at": datetime.now(UTC) - timedelta(days=30, minutes=1)}}
    )
    assert (await reading_of(client, sam))["can_check_out_again"] is True
    assert (await check_out(client, sam, "book-of-maya")).status_code == 201
    # Once only.
    again = await client.post(f"/checkouts/{checkout_id}/unblock", headers=maya)
    assert again.status_code == 409


async def test_only_the_blocking_author_can_unblock(client, database):
    checkout_id, _, (_, sam) = await blocked(client, database)
    assert (await client.post(f"/checkouts/{checkout_id}/unblock", headers=sam)).status_code == 404
    _, ana = await member(client, database, "Ana")
    assert (await client.post(f"/checkouts/{checkout_id}/unblock", headers=ana)).status_code == 404
    assert await database.checkout_blocks.count_documents({}) == 1


async def test_the_reader_s_own_report_still_counts_after_an_unblock(client, database):
    checkout_id, (_, maya), (_, sam) = await blocked(client, database)
    await client.post(f"/checkouts/{checkout_id}/report", json={"reason": "other"}, headers=sam)
    await client.post(f"/checkouts/{checkout_id}/unblock", headers=maya)
    await database.checkouts.update_one(
        {"_id": checkout_id}, {"$set": {"closed_at": datetime.now(UTC) - timedelta(days=31)}}
    )
    assert (await check_out(client, sam, "book-of-maya")).json()["detail"] == UNAVAILABLE


async def test_a_block_on_a_waiting_request_reads_exactly_like_a_decline(client, database):
    """Josef, 2026-12-07: same status, same copy; the reader is never told they were blocked."""
    (_, maya), (_, sam) = await pair(client, database)
    _, ana = await member(client, database, "Ana")
    declined, blocked = await asked(client, sam), await asked(client, ana)
    await client.post(f"/checkouts/{declined}/decline", headers=maya)
    await client.post(f"/checkouts/{blocked}/report", json={"reason": "selling", "block": True}, headers=maya)

    async def seen(headers, checkout_id):
        reading = (await client.get(f"/checkouts/{checkout_id}", headers=headers)).json()["reading"]
        thread = (await client.get(f"/messages/{checkout_id}", headers=headers)).json()
        own = {"id", "ended_at", "step_at", "created_at", "card"}
        return (
            {k: v for k, v in reading.items() if k not in own},
            (thread["can_write"], thread["open_until"], [m["event"] for m in thread["messages"]]),
        )

    assert await seen(sam, declined) == await seen(ana, blocked)


# Contact details after an end (Josef, 2026-12-07, boards E3/E4).


async def contacts(client, maya, sam, checkout_id):
    reading = (await client.get(f"/checkouts/{checkout_id}", headers=sam)).json()["reading"]
    lending = (await client.get(f"/checkouts/{checkout_id}", headers=maya)).json()["lending"]
    return reading["author_contact"], lending["reader_contact"]


@pytest.mark.parametrize("canceller", ["reader", "author"])
async def test_contact_details_stay_after_a_cancelled_meeting(client, database, canceller):
    (_, maya), (_, sam) = await pair(client, database)
    checkout_id = await asked(client, sam)
    await client.post(f"/checkouts/{checkout_id}/accept", headers=maya)
    await client.post(f"/checkouts/{checkout_id}/cancel", headers=sam if canceller == "reader" else maya)
    author, reader = await contacts(client, maya, sam, checkout_id)
    assert author is not None and reader is not None


@pytest.mark.parametrize("closing", [{"cancel": True}, {"block": True}])
async def test_a_report_or_block_hides_contact_details_for_both(client, database, closing):
    (_, maya), (_, sam) = await pair(client, database)
    checkout_id = await asked(client, sam)
    await client.post(f"/checkouts/{checkout_id}/accept", headers=maya)
    await client.post(f"/checkouts/{checkout_id}/report", json={"reason": "other", **closing}, headers=maya)
    assert await contacts(client, maya, sam, checkout_id) == (None, None)


async def test_a_report_after_a_cancel_hides_them_too(client, database):
    (_, maya), (_, sam) = await pair(client, database)
    checkout_id = await asked(client, sam)
    await client.post(f"/checkouts/{checkout_id}/accept", headers=maya)
    await client.post(f"/checkouts/{checkout_id}/cancel", headers=sam)
    await client.post(
        f"/checkouts/{checkout_id}/report", json={"reason": "other", "cancel": True}, headers=maya
    )
    assert await contacts(client, maya, sam, checkout_id) == (None, None)


@pytest.mark.parametrize("end", ["decline", "cancel"])
async def test_never_accepted_never_shows_contact_details(client, database, end):
    (_, maya), (_, sam) = await pair(client, database)
    checkout_id = await asked(client, sam)
    if end == "decline":
        await client.post(f"/checkouts/{checkout_id}/decline", headers=maya)
    else:
        await client.post(f"/checkouts/{checkout_id}/cancel", headers=sam)
    assert await contacts(client, maya, sam, checkout_id) == (None, None)


@pytest.mark.parametrize(
    "report", [{"reason": "other"}, {"reason": "other", "cancel": True}, {"reason": "other", "block": True}]
)
async def test_a_report_or_block_after_a_past_meet_hides_contact_details_for_both(client, database, report):
    (_, maya), (_, sam) = await pair(client, database)
    checkout_id = await asked(client, sam)
    await client.post(f"/checkouts/{checkout_id}/accept", headers=maya)
    await over(database, checkout_id)
    await answer(client, sam, checkout_id, "met")
    author, reader = await contacts(client, maya, sam, checkout_id)
    assert author is not None and reader is not None
    reporter = maya if report.get("block") else sam
    assert (
        await client.post(f"/checkouts/{checkout_id}/report", json=report, headers=reporter)
    ).status_code == 204
    assert await contacts(client, maya, sam, checkout_id) == (None, None)
    # Nor on the Past meets list.
    for headers in (maya, sam):
        meets = (await client.get("/checkouts/past-meets", headers=headers)).json()
        assert [meet["contact"] for meet in meets] == [None]
