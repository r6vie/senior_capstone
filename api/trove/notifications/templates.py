"""The wording of each email Trove sends. Keep each one short and in the product's voice."""

from trove.notifications.email import Email


def checkout_requested(
    reader_name: str, book_title: str, message: str, checkouts_url: str, answer_days: int
) -> Email:
    return Email(
        subject=f"{reader_name} would like to check out your book",
        heading="Someone would like to check out your book",
        paragraphs=[
            f"{reader_name} would like to check out \u201c{book_title}\u201d. Here is their note:",
            f"If you don\u2019t answer within {answer_days} days, the checkout closes quietly.",
        ],
        quote=message,
        button_text="Accept or decline",
        button_url=checkouts_url,
    )


def verification_code(code: str, verify_url: str) -> Email:
    return Email(
        subject=f"Your Trove code: {code}",
        heading="Confirm your email",
        paragraphs=[
            f"Your code is {code}.",
            "It works for 15 minutes. If you didn\u2019t sign up for Trove, ignore this email.",
        ],
        button_text="Enter your code",
        button_url=verify_url,
        show_unsubscribe=False,
    )


def password_reset_code(code: str, reset_url: str) -> Email:
    return Email(
        subject=f"Your Trove password code: {code}",
        heading="Reset your password",
        paragraphs=[
            f"Your code is {code}.",
            "It works for 15 minutes. If you didn\u2019t ask to reset your password, ignore this email; "
            "your password stays the same.",
        ],
        button_text="Choose a new password",
        button_url=reset_url,
        show_unsubscribe=False,
    )


def checkout_accepted_for_reader(author_name: str, book_title: str, checkouts_url: str) -> Email:
    # Link only: contact details stay in Trove, not copied into inboxes (C2, docs/trove.md §7).
    return Email(
        subject=f"{author_name} said yes",
        heading="Your checkout was accepted",
        paragraphs=[
            f"{author_name} said yes to your checkout of \u201c{book_title}\u201d.",
            "Open Trove to see their contact details and arrange the reading.",
        ],
        button_text="See contact details",
        button_url=checkouts_url,
    )


def checkout_accepted_for_author(reader_name: str, book_title: str, checkouts_url: str) -> Email:
    return Email(
        subject=f"You said yes to {reader_name}",
        heading="You accepted a checkout",
        paragraphs=[
            f"You said yes to {reader_name}\u2019s checkout of \u201c{book_title}\u201d.",
            "Open Trove to see their contact details and arrange the reading.",
        ],
        button_text="See contact details",
        button_url=checkouts_url,
    )


def new_message(sender_name: str, book_title: str, thread_url: str) -> Email:
    # Who and a link only: the conversation stays in Trove (C3, docs/trove.md §6). No sender means an
    # app note, such as a confirmed meeting time.
    if sender_name:
        subject = f"{sender_name} sent you a message"
        opening = f"{sender_name} sent you a message about \u201c{book_title}\u201d."
    else:
        subject = f"An update about \u201c{book_title}\u201d"
        opening = f"There\u2019s an update in your conversation about \u201c{book_title}\u201d."
    return Email(
        subject=subject,
        heading="New in your conversation",
        paragraphs=[opening, "Open Trove to read it and reply."],
        button_text="Read it",
        button_url=thread_url,
    )


def meeting_cancelled(canceller_name: str, book_title: str, checkout_url: str) -> Email:
    # Who and a link only, like a new message: any note they left is in the conversation.
    return Email(
        subject=f"{canceller_name} cancelled the meeting",
        heading="The meeting was cancelled",
        paragraphs=[
            f"{canceller_name} cancelled your meeting about \u201c{book_title}\u201d.",
            "Open Trove to read the conversation.",
        ],
        button_text="Open the checkout",
        button_url=checkout_url,
    )


def checkout_closed(book_title: str, checkout_url: str) -> Email:
    # Never why: a report is for the Trove team only (board E8).
    return Email(
        subject=f"Your checkout of \u201c{book_title}\u201d was closed",
        heading="This checkout was closed",
        paragraphs=[f"The checkout of \u201c{book_title}\u201d was closed, and so is its conversation."],
        button_text="Open the checkout",
        button_url=checkout_url,
    )


def welcome(first_name: str, app_url: str) -> Email:
    return Email(
        subject="Welcome to Trove",
        heading="Welcome to Trove",
        paragraphs=[f"Hi {first_name},", "Your account is ready. Next: find the book you\u2019d write."],
        button_text="Open Trove",
        button_url=app_url,
    )


def meeting_reminder(
    other_name: str,
    book_title: str,
    when: str,
    meeting_url: str,
    video_link: str | None,
    place_note: str | None,
) -> Email:
    paragraphs = [f"You are meeting {other_name} about \u201c{book_title}\u201d on {when}."]
    if video_link:
        paragraphs.append(f"Video link: {video_link}")
    if place_note:
        paragraphs.append(f"Where: {place_note}")
    return Email(
        subject=f"Reminder: you meet {other_name} soon",
        heading="Your meeting is coming up",
        paragraphs=paragraphs,
        button_text="See the details",
        button_url=meeting_url,
    )


AI_AWAY_REASONS = {
    "billing": "Anthropic says the account\u2019s credit balance is too low.",
    "auth": "Anthropic refused the API key (401 or 403): it may have been revoked or lost its access.",
    "budget": "Trove\u2019s own AI budget (AI_BUDGET_USD) is spent.",
}


def ai_away(reason: str, app_url: str) -> Email:
    """To the team, never a member: the AI stopped for a reason a person has to fix."""
    return Email(
        subject="Trove: the Librarian is away",
        heading="The AI has stopped answering",
        paragraphs=[
            AI_AWAY_REASONS.get(reason, reason),
            "Members see that the Librarian is away, and nothing they wrote is lost. Trove tries again "
            "every ten minutes and carries on by itself once it works.",
        ],
        button_text="Open Trove",
        button_url=app_url,
        show_unsubscribe=False,
    )
