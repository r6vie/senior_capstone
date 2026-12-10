from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from trove.notifications.email import BookCard, Bubble, Button, Email, Heading
from trove.notifications.images import art, dots_url
from trove.notifications.links import unsubscribe_token, user_id_from_unsubscribe_token
from trove.notifications.templates import welcome
from trove.notifications.times import free_time_rows, span, when

BOOK = BookCard("My book", "Maya Lee", "http://api/cover.png", "#6b97b8")


def test_member_text_is_escaped_in_html():
    email = Email(
        subject="Hi",
        preview="Hi",
        blocks=[
            Heading("<i>Hi</i>"),
            Bubble("<b>Sam</b>", "<script>x</script>"),
            Button("Go", "https://e.com"),
        ],
    )
    _, text, html = email.render("https://example.com/unsubscribe")
    assert "<script>" in text
    assert "<script>" not in html and "<b>Sam</b>" not in html and "<i>Hi</i>" not in html
    assert "Turn off checkout emails" in html


def test_every_email_has_the_shared_layout_and_a_plain_text_part():
    _, text, html = welcome("Maya", "http://app/interview", "http://api/shelf.png", (352, 166)).render("u")
    # The wordmark on paper, the card's 2px ink line, one red button, the footer line.
    assert 'alt="Trove"' in html and "border:2px solid #111111" in html
    assert html.count('class="ebtn"') == 1 and "#d42a27" in html
    assert "You get this email because you made a Trove account." in html
    # The same words in the plain text.
    assert "Welcome to Trove, Maya" in text and "Start my book: http://app/interview" in text
    # Under Gmail's 102 KB clip, with room to spare.
    assert len(html.encode()) < 30_000


def test_unsubscribe_tokens_cannot_be_forged():
    token = unsubscribe_token("user-1")
    assert user_id_from_unsubscribe_token(token) == "user-1"
    assert user_id_from_unsubscribe_token(token.replace("user-1", "user-2")) is None
    assert user_id_from_unsubscribe_token("garbage") is None


def test_welcome_email_uses_first_name():
    subject, text, html = welcome("Maya", "http://app/interview", "http://api/shelf.png", (352, 166)).render(
        "u"
    )
    assert subject == "Welcome to Trove"
    assert "Welcome to Trove, Maya" in text
    assert 'alt="A shelf of books, with a space for yours"' in html


def test_the_code_emails_have_the_code_in_the_subject_and_six_boxes():
    from trove.notifications.templates import password_reset_code, verification_code

    subject, text, html = verification_code("482915", "sam@example.com").render("u")
    assert subject == "Your Trove code: 482915"
    assert html.count('class="ecode-d"') == 6
    # M1 has no button: the confirm screen is already open.
    assert 'class="ebtn"' not in html
    assert "asked for on Trove with sam@example.com" in text
    subject, _, html = password_reset_code("730264", "http://app/reset-password", "sam@example.com").render(
        "u"
    )
    assert subject == "Your Trove password code: 730264"
    assert html.count('class="ebtn"') == 1 and "CHOOSE A NEW PASSWORD" in html


async def test_unsubscribe_link_turns_off_email(client, database):
    await database.users.insert_one({"_id": "user-1", "email": "a@example.com", "is_active": True})
    token = unsubscribe_token("user-1")
    page = await client.get("/notifications/unsubscribe", params={"token": token})
    assert page.status_code == 200
    assert (await database.users.find_one({"_id": "user-1"})).get("email_notifications") is None

    done = await client.post("/notifications/unsubscribe", params={"token": token})
    assert done.status_code == 200
    assert (await database.users.find_one({"_id": "user-1"}))["email_notifications"] is False


def test_new_checkout_email_quotes_the_readers_note_and_says_by_when():
    from trove.notifications.templates import checkout_requested

    subject, text, html = checkout_requested(
        "Sam Lee", "Sam", BOOK, "<b>Hello</b>", "http://app/checkouts/c1", "Saturday, December 12"
    ).render("http://unsubscribe")
    assert subject == "Sam Lee would like to check out your book"
    assert "\u201c<b>Hello</b>\u201d" in text
    assert "<b>Hello</b>" not in html
    assert "Answer Sam: http://app/checkouts/c1" in text
    assert "Answer by Saturday, December 12, or the checkout closes quietly." in text


def test_accepted_emails_show_the_free_time_and_never_contact_details():
    from trove.notifications.templates import checkout_accepted_for_author, checkout_accepted_for_reader

    rows = [("Thu, Dec 10", "4:00 to 6:00 PM")]
    subject, text, html = checkout_accepted_for_reader(
        "Maya Lee", "Maya", BOOK, rows, "Eastern Time", "http://app/checkouts/c1"
    ).render("http://u")
    assert subject == "Maya Lee said yes"
    assert (
        "Maya\u2019s free time:" in text and "Thu, Dec 10: 4:00 to 6:00 PM" in text and "Eastern Time" in text
    )
    assert "Pick a time: http://app/checkouts/c1" in text
    subject, text, html = checkout_accepted_for_author(
        "Sam Lee", "Sam", BOOK, rows, "Eastern Time", "http://app/checkouts/c1", "http://app/checkouts/c1"
    ).render("http://u")
    assert subject == "You said yes to Sam Lee"
    assert "Change my free time" in text
    # No red: there's nothing she has to do.
    assert 'class="ebtn"' not in html
    assert "@" not in text.replace("http://u", "")


async def test_accepted_emails_respect_each_persons_email_switch(client, database, capsys):
    from tests.test_checkouts import check_out, member
    from trove.notifications.service import notify_checkout_accepted

    maya_id, _ = await member(client, database, "Maya")
    sam_id, sam = await member(client, database, "Sam")
    checkout = (await check_out(client, sam, "book-of-maya")).json()
    await database.users.update_one({"_id": sam_id}, {"$set": {"email_notifications": False}})
    capsys.readouterr()
    await notify_checkout_accepted(
        database, checkout_id=checkout["id"], reader_name="Sam Lee", author_name="Maya Lee"
    )
    printed = capsys.readouterr().out
    # Without SMTP, emails are printed instead of sent: only the author's went out.
    assert f"To user {maya_id}: You said yes to Sam Lee" in printed
    assert sam_id not in printed


def test_new_message_email_says_who_and_when_but_never_the_text():
    from trove.notifications.templates import new_message

    subject, text, _ = new_message("Sam Lee", "9:01 AM", BOOK, "http://app/checkouts/c1").render("http://u")
    assert subject == "Sam Lee sent you a message"
    assert "Sam Lee, 9:01 AM" in text
    assert "Read it: http://app/checkouts/c1" in text


async def test_new_message_emails_respect_the_email_switch(database, capsys):
    from trove.notifications.service import notify_new_message

    await database.users.insert_one(
        {"_id": "u1", "email": "a@example.com", "is_active": True, "email_notifications": False}
    )
    status = await notify_new_message(
        database,
        message_id="m1",
        checkout_id="c1",
        recipient_id="u1",
        sender_name="Sam",
        sent_at=datetime.now(UTC),
    )
    assert status == "skipped"
    assert "u1" not in capsys.readouterr().out


def test_cancelled_meeting_and_closed_checkout_emails_link_to_the_checkout_page():
    from trove.notifications.templates import checkout_closed, meeting_cancelled

    zone = ZoneInfo("America/New_York")
    start = datetime(2026, 12, 10, 21, 0, tzinfo=UTC)
    hour = when(start, start + timedelta(minutes=30), zone)
    subject, text, _ = meeting_cancelled("Maya Lee", BOOK, hour, "http://app/checkouts/c1").render("http://u")
    assert subject == "Maya Lee cancelled the meeting"
    assert "Cancelled: Thursday, December 10, 4:00 PM, until 4:30 PM, Eastern Time" in text
    assert "Open the conversation: http://app/checkouts/c1" in text
    subject, text, html = checkout_closed(BOOK, "http://app/checkouts/c1").render("http://u")
    # Never why: a report is for the Trove team only. Quiet: no band and no red.
    assert "report" not in text.lower() and "http://app/checkouts/c1" in text
    assert 'class="ebtn"' not in html and "dots-" not in html


def test_the_reminder_says_where_or_asks_for_a_link():
    from trove.notifications.templates import meeting_reminder

    zone = ZoneInfo("America/New_York")
    start = datetime(2026, 12, 10, 21, 0, tzinfo=UTC)
    hour = when(start, start + timedelta(minutes=30), zone)
    url = "http://app/checkouts/c1"
    reminder = meeting_reminder("Sam Lee", BOOK, hour, "4:00 PM", url, "https://meet.google.com/abc", None)
    subject, text, html = reminder.render("u")
    assert subject == "Today at 4:00 PM: you meet Sam Lee"
    assert "https://meet.google.com/abc" in text and "camera.png" in html and "OPEN THE CHECKOUT" in html
    _, text, html = meeting_reminder(
        "Sam Lee", BOOK, hour, "4:00 PM", url, None, "Kelvin Smith Library"
    ).render("u")
    assert "Kelvin Smith Library" in text and "pin.png" in html
    _, text, html = meeting_reminder("Sam Lee", BOOK, hour, "4:00 PM", url, None, None).render("u")
    assert "No video link yet" in text and "Add a link: http://app/checkouts/c1" in text


def test_free_time_reads_in_the_member_s_own_zone():
    zone = ZoneInfo("America/New_York")
    now = datetime(2026, 12, 8, 14, 0, tzinfo=UTC)
    stretches = [
        (datetime(2026, 12, 11, 15, 0, tzinfo=UTC), datetime(2026, 12, 11, 17, 0, tzinfo=UTC)),
        (datetime(2026, 12, 10, 21, 0, tzinfo=UTC), datetime(2026, 12, 10, 23, 0, tzinfo=UTC)),
        (datetime(2026, 12, 1, 21, 0, tzinfo=UTC), datetime(2026, 12, 1, 23, 0, tzinfo=UTC)),  # past
    ]
    assert free_time_rows(stretches, zone, now) == [
        ("Thu, Dec 10", "4:00 to 6:00 PM"),
        ("Fri, Dec 11", "10:00 AM to 12:00 PM"),
    ]
    late = datetime(2026, 12, 11, 3, 0, tzinfo=UTC)  # 10 PM
    assert span(late, late + timedelta(hours=2), zone) == "10:00 PM to 12:00 AM"
    assert span(late, late + timedelta(hours=3), zone) == "10:00 PM to Fri, Dec 11, 1:00 AM"


async def test_the_pictures_in_emails_are_served(client):
    for name in ("wordmark.png", "camera.png", "pin-muted.png"):
        found = await client.get(f"/notifications/art/{name}")
        assert found.status_code == 200 and found.content.startswith(b"\x89PNG")
        assert found.headers["cache-control"] == "public, max-age=31536000, immutable"
    assert dots_url("#6B97B8", 34, "up").endswith("/notifications/art/dots-6b97b8-34-up-11.png")
    band = await client.get("/notifications/art/dots-6b97b8-34-up-11.png")
    assert band.status_code == 200 and band.content == art("dots-6b97b8-34-up-11.png")
    for bad in ("dots-zzzzzz-34-up-11.png", "dots-6b97b8-9999-up-11.png", "..%2Fservice.py"):
        assert (await client.get(f"/notifications/art/{bad}")).status_code == 404


async def test_checkout_emails_link_to_the_checkout_s_own_page():
    from trove.notifications.service import checkout_url

    assert checkout_url("c1").endswith("/checkouts/c1")


async def test_deleting_an_account_leaves_no_notification_records(client, database):
    await client.post(
        "/auth/signup",
        json={
            "first_name": "Sam",
            "last_name": "Lee",
            "email": "sam@example.com",
            "password": "a long passphrase",
        },
    )
    login = await client.post(
        "/auth/login", json={"email": "sam@example.com", "password": "a long passphrase"}
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    me = (await client.get("/auth/me", headers=headers)).json()
    await database.notifications.insert_one(
        {"_id": f"welcome:{me['id']}", "user_id": me["id"], "status": "sent"}
    )
    deleted = await client.request("DELETE", "/auth/me", json={"email": me["email"]}, headers=headers)
    assert deleted.status_code == 204
    assert await database.notifications.count_documents({"user_id": me["id"]}) == 0
