"""Sending through Brevo's web API, for hosts that block SMTP ports. Nothing here touches the network."""

import asyncio
import json
import logging
from datetime import UTC, datetime, timedelta
from io import BytesIO
from urllib.error import HTTPError

import pytest

from trove.core.config import get_settings
from trove.notifications import service
from trove.notifications.service import notify_welcome


class FakeResponse:
    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def read(self):
        return b"{}"


@pytest.fixture
def brevo(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "brevo_api_key", "test-key-not-real")
    monkeypatch.setattr(settings, "email_from", "Trove <trove@example.com>")
    sent = []

    def fake_urlopen(request, timeout):
        sent.append(request)
        return FakeResponse()

    def no_smtp(*_args, **_kwargs):
        raise AssertionError("SMTP must not be used when a Brevo key is set")

    monkeypatch.setattr(service, "urlopen", fake_urlopen)
    monkeypatch.setattr(service.smtplib, "SMTP", no_smtp)
    return sent


async def make_member(database) -> str:
    await database.users.insert_one({"_id": "u1", "email": "sam@case.edu", "is_active": True})
    return "u1"


async def test_mail_goes_through_the_web_api_not_smtp(database, brevo):
    status = await notify_welcome(database, await make_member(database), "Sam")
    assert status == "sent"
    request = brevo[0]
    assert request.full_url == "https://api.brevo.com/v3/smtp/email"
    assert request.get_method() == "POST"
    assert request.get_header("Api-key") == "test-key-not-real"
    body = json.loads(request.data)
    assert body["sender"] == {"email": "trove@example.com", "name": "Trove"}
    assert body["to"] == [{"email": "sam@case.edu"}]
    assert body["subject"] == "Welcome to Trove"
    assert "Welcome to Trove, Sam" in body["textContent"]
    assert "<h1" in body["htmlContent"]


async def test_the_key_is_never_in_the_message(database, brevo):
    await notify_welcome(database, await make_member(database), "Sam")
    assert "test-key-not-real" not in brevo[0].data.decode()


async def test_a_refusal_is_a_failed_send_with_the_reason_logged(database, brevo, monkeypatch, caplog):
    def refuse(request, timeout):
        raise HTTPError(request.full_url, 401, "Unauthorized", {}, BytesIO(b'{"message":"Key not found"}'))

    monkeypatch.setattr(service, "urlopen", refuse)
    with caplog.at_level(logging.WARNING):
        status = await notify_welcome(database, await make_member(database), "Sam")
    assert status == "failed"
    assert "HTTPError 401" in caplog.text
    assert "Key not found" in caplog.text
    assert "sam@case.edu" not in caplog.text
    assert "test-key-not-real" not in caplog.text


async def test_a_failed_send_is_retried_by_the_next_call(database, brevo, monkeypatch):
    calls = []

    def flaky(request, timeout):
        calls.append(request)
        if len(calls) <= 1 + len(service.RETRY_DELAYS):
            raise TimeoutError
        return FakeResponse()

    monkeypatch.setattr(service, "urlopen", flaky)
    user = await make_member(database)
    assert await notify_welcome(database, user, "Sam") == "failed"
    assert await notify_welcome(database, user, "Sam") == "sent"


async def test_a_passing_failure_is_tried_again_in_the_same_call(database, brevo, monkeypatch):
    calls = []

    def flaky(request, timeout):
        calls.append(request)
        if len(calls) == 1:
            raise TimeoutError
        if len(calls) == 2:
            raise HTTPError(request.full_url, 503, "Unavailable", {}, BytesIO(b"busy"))
        return FakeResponse()

    monkeypatch.setattr(service, "urlopen", flaky)
    assert await notify_welcome(database, await make_member(database), "Sam") == "sent"
    assert len(calls) == 3


async def test_a_refusal_is_not_tried_again(database, brevo, monkeypatch):
    calls = []

    def refuse(request, timeout):
        calls.append(request)
        raise HTTPError(request.full_url, 400, "Bad Request", {}, BytesIO(b'{"message":"invalid email"}'))

    monkeypatch.setattr(service, "urlopen", refuse)
    assert await notify_welcome(database, await make_member(database), "Sam") == "failed"
    assert len(calls) == 1


async def test_a_send_stuck_pending_is_taken_over_after_a_while(database, brevo):
    user = await make_member(database)
    long_ago = datetime.now(UTC) - service.STUCK_AFTER - timedelta(minutes=1)
    await database.notifications.insert_one(
        {"_id": f"welcome:{user}", "user_id": user, "status": "pending", "created_at": long_ago}
    )
    assert await notify_welcome(database, user, "Sam") == "sent"
    assert len(brevo) == 1


async def test_a_send_still_in_flight_is_a_duplicate(database, brevo):
    user = await make_member(database)
    now = datetime.now(UTC)
    await database.notifications.insert_one(
        {"_id": f"welcome:{user}", "user_id": user, "status": "pending", "created_at": now, "claimed_at": now}
    )
    assert await notify_welcome(database, user, "Sam") == "duplicate"
    assert brevo == []


async def test_without_any_key_or_smtp_the_email_is_printed(database, capsys, monkeypatch):
    monkeypatch.setattr(get_settings(), "brevo_api_key", "")
    status = await notify_welcome(database, await make_member(database), "Sam")
    assert status == "logged"
    assert "Welcome to Trove" in capsys.readouterr().out


# The outbox: an email that fails every try in the call is kept and tried again later.


def failing(monkeypatch, *, times: int, error=TimeoutError):
    """Brevo fails the next `times` sends, then takes them. Returns the requests that got through."""
    calls, sent = [], []

    def flaky(request, timeout):
        calls.append(request)
        if len(calls) <= times:
            raise error
        sent.append(request)
        return FakeResponse()

    monkeypatch.setattr(service, "urlopen", flaky)
    return sent


async def fails_in_the_call(database, monkeypatch, user="u1") -> int:
    """A welcome email that fails all its tries in the call. Returns how many sends that took."""
    tries = 1 + len(service.RETRY_DELAYS)
    failing(monkeypatch, times=tries)
    assert await notify_welcome(database, user, "Sam") == "failed"
    return tries


async def make_due(database):
    await database.email_outbox.update_many(
        {}, {"$set": {"next_at": datetime.now(UTC) - timedelta(seconds=1)}}
    )


async def test_an_email_that_keeps_failing_is_kept_and_sent_later(database, brevo, monkeypatch):
    await make_member(database)
    await fails_in_the_call(database, monkeypatch)
    [entry] = await database.email_outbox.find().to_list()
    assert entry["_id"] == "welcome:u1" and entry["tries"] == 0
    assert entry["next_at"] - entry["created_at"] == service.OUTBOX_WAITS[0]
    # Message bodies only: no unsubscribe token, no address.
    stored = json.dumps({k: entry[k] for k in ("subject", "text", "html")})
    # (The welcome's footer has no unsubscribe link; the checkout emails' placeholder is checked in
    # test_the_outbox_keeps_no_unsubscribe_token.)
    assert "token=" not in stored
    assert "sam@case.edu" not in str(entry)

    assert await service.send_due(database) == [], "not before its wait is over"
    await make_due(database)
    sent = failing(monkeypatch, times=0)
    assert await service.send_due(database) == ["sent"]
    body = json.loads(sent[0].data)
    assert body["to"] == [{"email": "sam@case.edu"}] and "Welcome to Trove, Sam" in body["textContent"]
    assert service.UNSUBSCRIBE_PLACEHOLDER not in sent[0].data.decode()
    assert await database.email_outbox.count_documents({}) == 0
    assert (await database.notifications.find_one({"_id": "welcome:u1"}))["status"] == "sent"
    assert await service.send_due(database) == []


async def test_the_outbox_waits_longer_each_time_then_gives_up(database, brevo, monkeypatch, caplog):
    await make_member(database)
    await fails_in_the_call(database, monkeypatch)
    failing(monkeypatch, times=100)
    for tries, wait in enumerate(service.OUTBOX_WAITS[1:], start=1):
        await make_due(database)
        before = datetime.now(UTC)
        assert await service.send_due(database) == ["failed"]
        entry = await database.email_outbox.find_one({})
        assert entry["tries"] == tries
        assert (
            before + wait - timedelta(seconds=5)
            <= entry["next_at"].replace(tzinfo=UTC)
            <= before + wait + timedelta(seconds=5)
        )
    await make_due(database)
    with caplog.at_level(logging.ERROR):
        assert await service.send_due(database) == ["given up"]
    assert "Gave up on an email to user u1" in caplog.text and "sam@case.edu" not in caplog.text
    assert await database.email_outbox.count_documents({}) == 0
    assert (await database.notifications.find_one({"_id": "welcome:u1"}))["status"] == "failed"


async def test_the_dedupe_key_keeps_it_to_one_email(database, brevo, monkeypatch):
    await make_member(database)
    await fails_in_the_call(database, monkeypatch)
    # The next call with the same key gets it out first: the outbox lets it go and sends nothing more.
    sent = failing(monkeypatch, times=0)
    assert await notify_welcome(database, "u1", "Sam") == "sent"
    assert await database.email_outbox.count_documents({}) == 0
    await database.email_outbox.insert_one(
        {
            "_id": "welcome:u1",
            "user_id": "u1",
            "subject": "s",
            "text": "t",
            "html": "h",
            "tries": 0,
            "next_at": datetime.now(UTC) - timedelta(seconds=1),
        }
    )
    assert await service.send_due(database) == ["duplicate"]
    assert len(sent) == 1
    assert await database.email_outbox.count_documents({}) == 0


async def test_two_processes_looking_at_once_send_it_once(database, brevo, monkeypatch):
    await make_member(database)
    await fails_in_the_call(database, monkeypatch)
    await make_due(database)
    sent = failing(monkeypatch, times=0)
    first, second = await asyncio.gather(service.send_due(database), service.send_due(database))
    assert sorted(first + second) == ["sent"]
    assert len(sent) == 1


async def test_an_unsubscribed_or_deleted_member_gets_nothing_from_the_outbox(database, brevo, monkeypatch):
    await make_member(database)
    await fails_in_the_call(database, monkeypatch)
    await database.users.update_one({"_id": "u1"}, {"$set": {"email_notifications": False}})
    await make_due(database)
    sent = failing(monkeypatch, times=0)
    assert await service.send_due(database) == ["skipped"]
    assert sent == [] and await database.email_outbox.count_documents({}) == 0

    await database.users.update_one({"_id": "u1"}, {"$set": {"email_notifications": True}})
    await database.notifications.delete_many({})
    await fails_in_the_call(database, monkeypatch)
    await service.forget_member(database, "u1")
    assert await database.email_outbox.count_documents({}) == 0


async def test_codes_are_never_kept(database, brevo, monkeypatch):
    await make_member(database)
    failing(monkeypatch, times=100)
    assert await service.notify_verification_code(database, "u1", "123456", "sam@case.edu") == "failed"
    assert await service.notify_password_reset_code(database, "u1", "654321", "sam@case.edu") == "failed"
    assert await database.email_outbox.count_documents({}) == 0


async def test_requests_look_at_the_outbox_at_most_once_a_minute(database, monkeypatch):
    looks = []

    async def send_due(database, **_):
        looks.append(database)
        return []

    monkeypatch.setattr(service, "send_due", send_due)
    service.send_due_soon(database)
    service.send_due_soon(database)
    await asyncio.sleep(0)
    assert len(looks) == 1
    service._last_outbox_look -= service.OUTBOX_LOOK_EVERY
    service.send_due_soon(database)
    await asyncio.sleep(0)
    assert len(looks) == 2


async def test_ordinary_traffic_sends_what_is_due(client, database, brevo, monkeypatch):
    from trove.main import app

    await make_member(database)
    await fails_in_the_call(database, monkeypatch)
    await make_due(database)
    sent = failing(monkeypatch, times=0)
    monkeypatch.setattr(app.state, "database", database, raising=False)
    monkeypatch.setattr(app.state, "database_ready", True, raising=False)
    assert (await client.get("/health")).status_code == 200
    await asyncio.gather(*service._outbox_tasks)
    assert len(sent) == 1
    assert await database.email_outbox.count_documents({}) == 0


async def test_the_outbox_keeps_no_unsubscribe_token(database, brevo, monkeypatch):
    from trove.notifications import templates
    from trove.notifications.email import BookCard

    await make_member(database)
    sent = failing(monkeypatch, times=1 + len(service.RETRY_DELAYS))
    book = BookCard("My book", "Maya Lee", "http://api/cover.png", "#6b97b8")
    made = templates.new_message("Maya Lee", "9:01 AM", book, "http://app/checkouts/c1").render
    assert await service.notify_once(database, "new-message:m1:u1", "u1", made) == "failed"
    [entry] = await database.email_outbox.find().to_list()
    stored = json.dumps({k: entry[k] for k in ("subject", "text", "html")})
    assert "token=" not in stored and service.UNSUBSCRIBE_PLACEHOLDER in stored
    await make_due(database)
    assert await service.send_due(database) == ["sent"]
    body = json.loads(sent[0].data)
    # Put back at send time: the member's own signed link.
    assert "token=u1." in body["textContent"] and service.UNSUBSCRIBE_PLACEHOLDER not in sent[0].data.decode()
