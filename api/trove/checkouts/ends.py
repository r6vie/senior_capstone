"""How a checkout ended, and what each end allows: the ends table of the checkout design (CheckoutsReview, approved
by Josef on 2026-12-07; docs/trove.md §6). Every rule that depends on how a checkout ended reads from here, so a
change to the table is a change to this file.

| End               | Conversation                         | The reader can check out the book again |
|-------------------|--------------------------------------|-----------------------------------------|
| checkout_cancelled| closes at once                       | at once                                 |
| unavailable       | closes at once                       | 30 days after it closed                 |
| meeting_cancelled | open 7 days, then reads only         | at once                                 |
| didnt_meet        | open 7 days, then reads only         | at once                                 |
| unanswered        | open 7 days, then reads only         | at once                                 |
| met               | open 7 days, then reads only         | 30 days after the reading               |
| closed            | closes at once, for both             | never                                   |
| account_deleted   | gone                                 | never                                   |

`unavailable` is a decline or a lapse, which read the same to the reader. `closed` is a report that cancelled the
checkout, or an author's block; a blocked reader sees it as `unavailable`, so they're never told (`end_for`). `unanswered` (nobody answered "Did you meet?") isn't in the board's table; it's
treated like `didnt_meet` (not a Past meet). After any report between the two people, even one that cancelled
nothing, neither can check out the other's book again (`service.reported_between`).
"""

from datetime import UTC, datetime, timedelta
from typing import Literal

AFTER_END_DAYS = 7  # the conversation stays open this long after an end that follows the yes
RETRY_DAYS = 30

End = Literal[
    "checkout_cancelled",
    "unavailable",
    "meeting_cancelled",
    "didnt_meet",
    "unanswered",
    "met",
    "closed",
    "account_deleted",
]

# Stored values, repeated from service.py so this module stands alone.
_REQUESTED, _ACCEPTED, _DECLINED, _CANCELLED, _EXPIRED, _RETURNED = (
    "requested",
    "accepted",
    "declined",
    "cancelled",
    "expired",
    "returned",
)
ACCOUNT_DELETED = "account_deleted"
REPORTED = "reported"  # `closed_reason` of a checkout a report closed (with cancel, or a block)


def _utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _answers(checkout: dict) -> list[str]:
    return [entry["answer"] for entry in (checkout.get("answers") or {}).values()]


def end_of(checkout: dict) -> End | None:
    """How this checkout ended, or None while it's open."""
    reason = checkout.get("closed_reason")
    if reason == ACCOUNT_DELETED:
        return "account_deleted"
    if reason == REPORTED:
        return "closed"
    status = checkout["status"]
    if status in (_REQUESTED, _ACCEPTED):
        return None
    if status in (_DECLINED, _EXPIRED):
        return "unavailable"
    if status == _CANCELLED:
        return "meeting_cancelled" if checkout.get("answered_at") else "checkout_cancelled"
    answers = _answers(checkout)
    if "no" in answers:
        return "didnt_meet"
    return "met" if "met" in answers else "unanswered"


def end_for(checkout: dict, user_id: str) -> End | None:
    """How this checkout ended, as this member is shown it: a reader the author blocked sees what any turned-away
    reader sees (board E8)."""
    end = end_of(checkout)
    if end == "closed" and checkout.get("blocked") and checkout.get("reader_id") == user_id:
        return "unavailable"
    return end


def ended_at(checkout: dict) -> datetime | None:
    when = checkout.get("returned_at") or checkout.get("closed_at")
    return _utc(when) if when else None


def conversation_open_until(checkout: dict) -> datetime | None:
    """Until when the two can still write after an end that follows the yes. None while open or once closed
    at once."""
    end = end_of(checkout)
    if end in ("meeting_cancelled", "didnt_meet", "unanswered", "met") and not checkout.get(
        "conversation_closed"
    ):
        at = ended_at(checkout)
        return at + timedelta(days=AFTER_END_DAYS) if at else None
    return None


NEVER = datetime.max.replace(tzinfo=UTC)


def check_out_again_from(checkout: dict) -> datetime | None:
    """When the reader may check out this book again after this checkout: None while it's open, `NEVER` when
    they can't, otherwise a moment (possibly already past)."""
    end = end_of(checkout)
    if end is None:
        return None
    at = ended_at(checkout) or datetime.min.replace(tzinfo=UTC)
    if end == "closed" and checkout.get("unblocked_at"):
        # The author undid her block: the usual rules again, as after a decline (Josef, 2026-12-07).
        return at + timedelta(days=RETRY_DAYS)
    if end in ("closed", "account_deleted"):
        return NEVER
    if end in ("unavailable", "met"):
        return at + timedelta(days=RETRY_DAYS)
    return at
