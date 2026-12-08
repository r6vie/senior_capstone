from trove.notifications.email import Email
from trove.notifications.links import unsubscribe_token, user_id_from_unsubscribe_token
from trove.notifications.templates import welcome


def test_member_text_is_escaped_in_html():
    email = Email(
        subject="Hi",
        heading="Hi",
        paragraphs=["<script>x</script>"],
        button_text="Go",
        button_url="https://example.com",
    )
    _, text, html = email.render("https://example.com/unsubscribe")
    assert "<script>" in text
    assert "<script>" not in html
    assert "Unsubscribe" in html


def test_unsubscribe_tokens_cannot_be_forged():
    token = unsubscribe_token("user-1")
    assert user_id_from_unsubscribe_token(token) == "user-1"
    assert user_id_from_unsubscribe_token(token.replace("user-1", "user-2")) is None
    assert user_id_from_unsubscribe_token("garbage") is None


def test_welcome_email_uses_first_name():
    subject, text, _ = welcome("Maya", "http://app").render("http://unsubscribe")
    assert subject == "Welcome to Trove"
    assert "Hi Maya," in text


async def test_unsubscribe_link_turns_off_email(client, database):
    await database.users.insert_one({"_id": "user-1", "email": "a@example.com", "is_active": True})
    token = unsubscribe_token("user-1")
    page = await client.get("/notifications/unsubscribe", params={"token": token})
    assert page.status_code == 200
    assert (await database.users.find_one({"_id": "user-1"})).get("email_notifications") is None

    done = await client.post("/notifications/unsubscribe", params={"token": token})
    assert done.status_code == 200
    assert (await database.users.find_one({"_id": "user-1"}))["email_notifications"] is False


def test_new_checkout_email_quotes_the_readers_note():
    from trove.notifications.templates import checkout_requested

    subject, text, html = checkout_requested(
        "Sam Lee", "My book", "<b>Hello</b>", "http://app/checkouts", 7
    ).render("http://unsubscribe")
    assert subject == "Sam Lee would like to check out your book"
    assert '"<b>Hello</b>"' in text
    assert "<b>Hello</b>" not in html
    assert "http://app/checkouts" in text
    assert "within 7 days" in text


def test_accepted_emails_link_to_trove_without_contact_details():
    from trove.notifications.templates import checkout_accepted_for_author, checkout_accepted_for_reader

    subject, text, _ = checkout_accepted_for_reader("Maya Lee", "My book", "http://app/checkouts").render(
        "http://u"
    )
    assert subject == "Maya Lee said yes"
    assert "http://app/checkouts" in text
    subject, text, _ = checkout_accepted_for_author("Sam Lee", "My book", "http://app/checkouts").render(
        "http://u"
    )
    assert subject == "You said yes to Sam Lee"
    assert "@" not in text.replace("http://u", "")


async def test_accepted_emails_respect_each_persons_email_switch(database, capsys):
    from trove.notifications.service import notify_checkout_accepted

    await database.users.insert_many(
        [
            {"_id": "reader-1", "email": "sam@example.com", "is_active": True, "email_notifications": False},
            {"_id": "author-1", "email": "maya@example.com", "is_active": True},
        ]
    )
    await notify_checkout_accepted(
        database,
        checkout_id="c1",
        reader_id="reader-1",
        author_id="author-1",
        reader_name="Sam Lee",
        author_name="Maya Lee",
        book_title="My book",
    )
    printed = capsys.readouterr().out
    # Without SMTP, emails are printed instead of sent: only the author's went out.
    assert "To user author-1: You said yes to Sam Lee" in printed
    assert "reader-1" not in printed


def test_new_message_email_says_who_and_links_without_the_text():
    from trove.notifications.templates import new_message

    subject, text, _ = new_message("Sam Lee", "My book", "http://app/checkouts/c1/messages").render(
        "http://u"
    )
    assert subject == "Sam Lee sent you a message"
    assert "Sam Lee sent you a message about \u201cMy book\u201d." in text
    assert "http://app/checkouts/c1/messages" in text

    subject, text, _ = new_message("", "My book", "http://app/checkouts/c1/messages").render("http://u")
    assert subject == "An update about \u201cMy book\u201d"


async def test_new_message_emails_respect_the_email_switch(database, capsys):
    from trove.notifications.service import notify_new_message

    await database.users.insert_one(
        {"_id": "u1", "email": "a@example.com", "is_active": True, "email_notifications": False}
    )
    status = await notify_new_message(
        database, message_id="m1", checkout_id="c1", recipient_id="u1", sender_name="Sam", book_title="B"
    )
    assert status == "skipped"
    assert "u1" not in capsys.readouterr().out


def test_cancelled_meeting_and_closed_checkout_emails_link_to_the_checkout_page():
    from trove.notifications.templates import checkout_closed, meeting_cancelled

    subject, text, _ = meeting_cancelled("Maya Lee", "My book", "http://app/checkouts/c1").render("http://u")
    assert subject == "Maya Lee cancelled the meeting"
    assert "http://app/checkouts/c1" in text
    subject, text, _ = checkout_closed("My book", "http://app/checkouts/c1").render("http://u")
    # Never why: a report is for the Trove team only.
    assert "report" not in text.lower() and "http://app/checkouts/c1" in text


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
