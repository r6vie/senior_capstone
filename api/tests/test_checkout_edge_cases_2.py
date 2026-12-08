"""Edge cases from the 12-07 site-wide pass: no reminders after a cancel or report, one requested email a day per
reader and book, your own step not new, invisible messages refused, one report per double press, Nepal free time."""

from datetime import UTC, datetime, timedelta

import pytest

from tests.test_checkouts import check_out, member
from tests.test_free_time import accepted, pick, share, stretch
from tests.test_meetings import slot
from trove.checkouts import router as checkouts_router
from trove.meetings import service as meetings_service


@pytest.fixture
def reminders(monkeypatch):
    sent = []

    async def record(database, **details):
        sent.append(details)

    monkeypatch.setattr(meetings_service, "notify_meeting_reminder", record)
    return sent


async def test_no_meeting_reminder_after_the_checkout_is_cancelled(client, database, reminders):
    checkout_id, maya, sam = await accepted(client, database)
    start = slot(2, 10)
    await share(client, maya, checkout_id, stretch(start, 2))
    assert (await pick(client, sam, checkout_id, start)).status_code == 200
    # It's now the day before.
    await database.meetings.update_one(
        {"_id": checkout_id}, {"$set": {"start": datetime.now(UTC) + timedelta(hours=5)}}
    )
    # Sam cancels (or reports and cancels) the meeting.
    assert (await client.post(f"/checkouts/{checkout_id}/cancel", headers=sam)).status_code == 204

    # Anyone opening any meeting page runs the reminders.
    await meetings_service.send_reminders(database)
    assert reminders == [], "a cancelled meeting must not be reminded about"


async def test_no_meeting_reminder_after_a_report_that_cancels(client, database, reminders, monkeypatch):
    async def nothing(*args, **kwargs):
        return None

    checkout_id, maya, sam = await accepted(client, database)
    start = slot(2, 10)
    await share(client, maya, checkout_id, stretch(start, 2))
    assert (await pick(client, sam, checkout_id, start)).status_code == 200
    report = await client.post(
        f"/checkouts/{checkout_id}/report",
        json={"reason": "uncomfortable", "cancel": True},
        headers=sam,
    )
    assert report.status_code == 204
    # The day before.
    await database.meetings.update_one(
        {"_id": checkout_id}, {"$set": {"start": datetime.now(UTC) + timedelta(hours=6)}}
    )
    await meetings_service.send_reminders(database)
    assert reminders == [], "the reporter and the reported member must not get a reminder for it"


async def test_check_out_and_cancel_in_a_loop_does_not_email_the_author_every_time(client, database):
    """A reader can check out, cancel at once (allowed again at once), and check out again: each new checkout
    emails the author the reader's card (up to 1,000 characters). Nothing limits it."""
    emails = []

    async def record(database, **details):
        emails.append(details)

    checkouts_router.notify_checkout_requested, original = record, checkouts_router.notify_checkout_requested
    try:
        _, _maya = await member(client, database, "Maya")
        _, sam = await member(client, database, "Sam")
        statuses = []
        for round_ in range(10):
            made = await check_out(client, sam, "book-of-maya", card=f"Message number {round_}")
            statuses.append(made.status_code)
            if made.status_code != 201:
                break
            await client.post(f"/checkouts/{made.json()['id']}/cancel", headers=sam)
    finally:
        checkouts_router.notify_checkout_requested = original
    # Some brake must apply before ten emails reach the author.
    assert len(emails) < 10, f"{len(emails)} new-checkout emails to the author; statuses {statuses}"


async def test_your_own_step_is_not_a_new_message_for_you(client, database):
    checkout_id, maya, sam = await accepted(client, database)
    # Both have read the thread so far.
    for headers in (maya, sam):
        thread = (await client.get(f"/messages/{checkout_id}", headers=headers)).json()
        await client.post(
            f"/messages/{checkout_id}/read",
            json={"seen_up_to": thread["messages"][-1]["sent_at"]},
            headers=headers,
        )
    start = slot(2, 10)
    await share(client, maya, checkout_id, stretch(start, 2))
    lending = (await client.get("/checkouts", headers=maya)).json()["lending"][0]
    # Maya shared her own free time: the "New message" chip shouldn't light up for her own step.
    assert lending["new_messages"] is False


async def test_a_message_of_only_invisible_characters_is_refused(client, database):
    checkout_id, _maya, sam = await accepted(client, database)
    response = await client.post(f"/messages/{checkout_id}", json={"text": "​​"}, headers=sam)
    assert response.status_code == 422


async def test_a_double_submitted_report_with_cancel_is_stored_once(client, database, monkeypatch):
    async def nothing(*args, **kwargs):
        return None

    checkout_id, _maya, sam = await accepted(client, database)
    body = {"reason": "selling", "cancel": True}
    first = await client.post(f"/checkouts/{checkout_id}/report", json=body, headers=sam)
    second = await client.post(f"/checkouts/{checkout_id}/report", json=body, headers=sam)
    assert first.status_code == 204
    assert second.status_code == 204
    assert await database.checkout_reports.count_documents({"checkout_id": checkout_id}) == 1


async def test_a_nepal_member_can_share_free_time_on_their_own_hour(client, database):
    """+05:45: 10:00 local is 04:15 UTC. The browser sends UTC (toISOString), so every local :00/:30 is refused."""
    checkout_id, maya, _sam = await accepted(client, database)
    start_local = (
        (datetime.now(UTC) + timedelta(days=2))
        .astimezone(__import__("zoneinfo").ZoneInfo("Asia/Kathmandu"))
        .replace(hour=10, minute=0, second=0, microsecond=0)
    )
    start_utc = start_local.astimezone(UTC)
    response = await share(client, maya, checkout_id, stretch(start_utc, 2))
    assert response.status_code == 200, response.json()


async def test_no_librarian_call_for_a_reader_who_would_be_refused(client, database, fake_claude):
    checkout_id, maya, sam = await accepted(client, database)
    await client.post(
        f"/checkouts/{checkout_id}/report", json={"reason": "other", "block": True}, headers=maya
    )
    response = await client.post("/checkouts/start-note", json={"book_id": "book-of-maya"}, headers=sam)
    assert response.status_code == 409
    assert fake_claude.requests == []
