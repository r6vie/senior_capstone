"""Calls that think leave room to answer: each short-reply call has the budget, the effort and the schema it needs."""

import json
from datetime import UTC, datetime

import pytest

from tests.fakes import MIN_TOKENS_WHEN_THINKING, FakeClaude, check_room_to_answer, text_message
from trove.books.samples import sample_documents
from trove.checkouts import service as checkouts
from trove.discovery import service as discovery


def books() -> list[dict]:
    return sample_documents(datetime.now(UTC))


def thinks_with_room(request: dict, effort: str) -> None:
    assert request["thinking"] == {"type": "adaptive"}
    assert request["max_tokens"] >= MIN_TOKENS_WHEN_THINKING
    assert request["output_config"]["effort"] == effort
    assert request["output_config"]["format"]["type"] == "json_schema"


def test_the_fake_refuses_a_thinking_call_with_no_room():
    with pytest.raises(AssertionError, match="cut off"):
        check_room_to_answer({"system": "x", "max_tokens": 600})
    check_room_to_answer({"system": "x", "max_tokens": 600, "thinking": {"type": "disabled"}})
    check_room_to_answer({"system": "x", "max_tokens": MIN_TOKENS_WHEN_THINKING})


async def test_the_card_draft_has_room_to_think():
    claude = FakeClaude(
        [text_message(json.dumps({"card": "I run a bake sale and want to learn about queues."}))]
    )
    card = await checkouts.draft_card(claude, book=books()[0], first_name="Maya", answer="I run a bake sale.")
    assert card.startswith("I run a bake sale")
    thinks_with_room(claude.requests[0], checkouts.CARD_EFFORT)


async def test_the_start_note_has_room_to_think():
    author, reader = books()[0], books()[1]
    reply = {"note": "Where does a handoff break first?", "chapter_id": author["chapters"][0]["id"]}
    claude = FakeClaude([text_message(json.dumps(reply))])
    note, title = await checkouts.write_start(
        claude, book=author, first_name="Maya", reader_book=reader, avoid=[]
    )
    assert note and title == author["chapters"][0]["title"]
    thinks_with_room(claude.requests[0], checkouts.START_EFFORT)


async def test_the_recommendation_has_room_to_think():
    own, *candidates = books()[:4]
    claude = FakeClaude([text_message("{}")])
    # The reply is no use, so there's no pick; the request is what's checked here.
    assert await discovery._ask_librarian(claude, own, candidates) is None
    thinks_with_room(claude.requests[0], discovery.RECOMMENDATION_EFFORT)
