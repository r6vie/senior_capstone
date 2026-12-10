"""The interview without waits (Josef, 2026-12-08): a fixed first question at once, the next Sweep questions
written while the member answers, and a written-ahead question asked only if it still fits the answer."""

import asyncio
import base64
import json
from datetime import UTC, datetime

import pytest

from tests.fakes import FakeClaude, send_answer, send_skip, text_message
from tests.test_interview import SIGNUP, FakeEngine, minimal_pdf
from trove.interview import ahead, engine
from trove.interview import service as interview_service
from trove.interview.engine import Turn

REAL_PICK = ahead.pick
REAL_AFTER_SKIP = ahead.after_skip
LONG_ANSWER = (
    "I taught myself to fix the bakery's old oven after the repair man stopped coming out on Sundays."
)


@pytest.fixture
def fake_engine(monkeypatch, fake_claude):
    fake = FakeEngine()
    for name in ("next_turn", "write_titles", "draft_book", "finish_book", "write_blurb"):
        monkeypatch.setattr(engine, name, getattr(fake, name))
    monkeypatch.setattr(ahead, "still_fits", fake.still_fits)
    return fake


@pytest.fixture
async def headers(client):
    await client.post("/auth/signup", json=SIGNUP)
    login = await client.post("/auth/login", json={"email": SIGNUP["email"], "password": SIGNUP["password"]})
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


@pytest.fixture
def real_openers(monkeypatch):
    monkeypatch.setattr(ahead, "pick", REAL_PICK)
    monkeypatch.setattr(ahead, "after_skip", REAL_AFTER_SKIP)


def question_calls(fake: FakeEngine) -> list[dict]:
    return [call for name, call in fake.calls if name == "next_turn"]


# The bank.


def test_the_bank_holds_the_three_approved_first_questions():
    openers = ahead.openers()
    assert [o.question for o in openers.values()] == [
        "What's something you got good at that nobody formally taught you? Tell me about the first time it "
        "really mattered.",
        "Tell me about a decision you made that the people around you didn't expect. Take me back to when you "
        "made it.",
        "What's something you do differently from most people around you, at school, at work, or anywhere? "
        "Tell me about the last time it made a difference.",
    ]
    for opener in openers.values():
        # Each continues "Last time you were telling me about…": second person, starting in lowercase.
        assert opener.topic[0].islower() and opener.topic.split()[0] in ("something", "a")
        assert opener.area


def test_the_bank_holds_a_simple_fallback_kept_apart_from_the_first_questions():
    fallback = ahead.fixed(ahead.FALLBACK)
    assert fallback.question == (
        "What's something you spent a lot of your time on this past year, at school, at work, or on your own?"
    )
    assert fallback.topic.startswith("something") and fallback.area
    assert ahead.FALLBACK not in ahead.openers()


# The first question.


@pytest.mark.parametrize("with_resume", [False, True])
async def test_the_first_question_is_instant_and_fixed_with_or_without_a_resume(
    client, database, headers, fake_engine, real_openers, with_resume
):
    body = {"resume_pdf": base64.b64encode(minimal_pdf("Ran the assay lab")).decode()} if with_resume else {}
    started = (await client.post("/interview", json=body, headers=headers)).json()
    bank = {o.question: o for o in ahead.openers().values()}
    assert started["question"]["text"] in bank
    assert started["question"]["phase"] == "sweep"
    interview = await database.interviews.find_one({})
    opener = bank[started["question"]["text"]]
    assert interview["opener"] == opener.key and interview["topic"] == opener.topic
    # The only question call is the second one, written ahead behind the first, told which area it opened.
    [call] = question_calls(fake_engine)
    assert call["turns"] == [] and call["asking"] == opener.question and call["opened"] == opener.area
    assert ("assay lab" in (call["resume_text"] or "")) is with_resume
    assert interview["ahead"]["status"] == "ready"


async def test_starting_makes_no_ai_call_for_the_first_question(client, database, headers, monkeypatch):
    # No engine stand-in: a write ahead that fails (no replies queued) leaves the first question in place.
    claude = FakeClaude()
    from trove.ai.client import get_claude
    from trove.main import app

    app.dependency_overrides[get_claude] = lambda: claude
    try:
        started = await client.post("/interview", json={}, headers=headers)
    finally:
        app.dependency_overrides.pop(get_claude, None)
    assert started.status_code == 201 and started.json()["question"]["text"] == "Question 1?"
    assert (await database.interviews.find_one({}))["ahead"]["status"] == "failed"


def test_the_interviewer_is_told_what_is_being_answered_and_what_the_first_question_opened():
    blocks = engine._turn_blocks(
        [], "Résumé text", asking="What's something you got good at?", opened="a skill of their own"
    )
    text = "".join(block["text"] for block in blocks)
    assert f"Q1 [sweep]: What's something you got good at?\nA1: {engine.BEING_ANSWERED}" in text
    assert "Nothing in it may depend on that answer." in text
    assert "it opened a skill of their own" in text
    assert "There's a résumé: this is the question drawn from a pattern in it" in text
    later = "".join(
        block["text"]
        for block in engine._turn_blocks(
            [Turn(question=f"Q{n}?", answer=f"A{n}.", phase="sweep") for n in (1, 2)],
            "Résumé text",
            opened="a skill of their own",
        )
    )
    assert "There's a résumé" not in later and "it opened a skill of their own" in later


# Serving what was written ahead.


async def test_the_second_and_third_questions_come_from_the_write_ahead(
    client, database, headers, fake_engine
):
    await client.post("/interview", json={}, headers=headers)
    second = (await send_answer(client, headers, LONG_ANSWER)).json()
    # "Last time you were telling me about…" names the first question's own topic.
    assert second["question"]["text"] == "Question 2?" and second["topic"] == "topic 0"
    assert (await database.interviews.find_one({}))["topic"] == "topic 1"
    # Served as written, after a check that it fits; the third was written behind it, with the first answer in.
    names = [name for name, _ in fake_engine.calls]
    assert names == ["next_turn", "still_fits", "next_turn"]
    third_call = question_calls(fake_engine)[-1]
    assert [t.answer for t in third_call["turns"]] == [LONG_ANSWER] and third_call["asking"] == "Question 2?"

    third = (await send_answer(client, headers, LONG_ANSWER)).json()
    assert third["question"]["text"] == "Question 3?"
    # The Sweep is over: from the fourth question on, each is written after its answer, as before.
    assert (await database.interviews.find_one({}))["ahead"] is None
    fourth = (await send_answer(client, headers, LONG_ANSWER)).json()
    assert fourth["question"]["text"] == "Question 4?"
    assert question_calls(fake_engine)[-1]["asking"] is None


async def test_a_written_ahead_question_that_no_longer_fits_is_thrown_away(
    client, database, headers, fake_engine
):
    await client.post("/interview", json={}, headers=headers)
    fake_engine.fits_next = False
    state = (await send_answer(client, headers, "Nothing like that, really.")).json()
    # A fresh one, written with the answer in: the written-ahead one is never asked.
    fresh = question_calls(fake_engine)[1]
    assert fresh["asking"] is None and [t.answer for t in fresh["turns"]] == ["Nothing like that, really."]
    assert state["question"]["text"] == "Question 2?"
    interview = await database.interviews.find_one({})
    assert interview["ahead"]["asking"] == "Question 2?", "the next one is already being written behind it"


async def test_a_skip_keeps_the_written_ahead_question(client, headers, fake_engine):
    await client.post("/interview", json={}, headers=headers)
    state = (await send_skip(client, headers)).json()
    assert state["question"]["text"] == "Question 2?"
    assert len(question_calls(fake_engine)) == 2  # the second ahead, the third ahead: no fresh write


# Skips on the bank's questions (Josef, 2026-12-08).


async def test_skips_go_through_the_bank_then_the_fallback_then_the_written_ahead_question(
    client, database, headers, fake_engine, real_openers
):
    first = (await client.post("/interview", json={}, headers=headers)).json()["question"]["text"]
    bank = [o.question for o in ahead.openers().values()]
    shown = [first]
    for _ in range(2):
        shown.append((await send_skip(client, headers)).json()["question"]["text"])
    # The other two first questions, each once, with no question written for either.
    assert sorted(shown) == sorted(bank)
    fallback = (await send_skip(client, headers)).json()["question"]["text"]
    assert fallback == ahead.fixed(ahead.FALLBACK).question
    assert len(question_calls(fake_engine)) == 1, "only the write ahead from the start"
    interview = await database.interviews.find_one({})
    assert interview["topic"] == ahead.fixed(ahead.FALLBACK).topic
    # Every skip is a turn, so skips count toward the limits as before.
    assert [t["answer"] for t in interview["turns"]] == ["", "", ""]
    assert interview["ahead"]["asking"] == fallback and interview["ahead"]["status"] == "ready"

    # A skip on the fallback asks the question written ahead since the start.
    fourth = (await send_skip(client, headers)).json()
    assert fourth["question"]["text"] == "Question 2?"
    assert [name for name, _ in fake_engine.calls] == ["next_turn", "still_fits"]
    assert len((await database.interviews.find_one({}))["turns"]) == 4

    # Then the interviewer, told which fixed questions were skipped.
    await send_skip(client, headers)
    later = question_calls(fake_engine)[-1]
    areas = {o.question: o.area for o in [*ahead.openers().values(), ahead.fixed(ahead.FALLBACK)]}
    assert later["skipped"] == [areas[q] for q in [*shown, fallback]]


async def test_an_answer_after_one_skip_leaves_the_bank(client, database, headers, fake_engine, real_openers):
    await client.post("/interview", json={}, headers=headers)
    second = (await send_skip(client, headers)).json()["question"]["text"]
    assert second in [o.question for o in ahead.openers().values()]
    after = (await send_answer(client, headers, LONG_ANSWER)).json()
    # The written-ahead question, checked against the bank question actually answered.
    assert after["question"]["text"] == "Question 2?"
    [check] = [call for name, call in fake_engine.calls if name == "still_fits"]
    assert check["asked"] == second and check["answer"] == LONG_ANSWER
    # Off the bank: a skip now goes to the interviewer as usual, which hears of the first, skipped question.
    calls = len(question_calls(fake_engine))
    await send_skip(client, headers)
    interview = await database.interviews.find_one({})
    assert interview["current"].get("fixed") is None
    assert len(question_calls(fake_engine)) > calls
    first = ahead.fixed(interview["fixed_shown"][0])
    assert question_calls(fake_engine)[-1]["skipped"] == [first.area]


async def test_a_skip_on_a_bank_question_already_moved_past_is_stale(
    client, headers, fake_engine, real_openers
):
    await client.post("/interview", json={}, headers=headers)
    old_id = (await client.get("/interview", headers=headers)).json()["question"]["question_id"]
    await send_skip(client, headers)
    again = await client.post("/interview/skip", json={"question_id": old_id}, headers=headers)
    assert again.status_code == 409 and again.json()["already_saved"] is True


def test_the_interviewer_is_told_which_fixed_questions_were_skipped():
    turns = [Turn(question="Q1?", answer="", phase="sweep")]
    text = engine._status(turns, skipped=["a skill of their own"])
    assert "skipped fixed questions (not yours) on: a skill of their own." in text


async def test_an_answer_that_arrives_first_waits_for_the_write_ahead(client, database, headers, fake_engine):
    await client.post("/interview", json={}, headers=headers)
    interview = await database.interviews.find_one({})
    ready = interview["ahead"]
    await database.interviews.update_one({}, {"$set": {"ahead.status": "writing"}})

    async def finish_writing():
        await asyncio.sleep(0.3)
        await database.interviews.update_one({}, {"$set": {"ahead.status": "ready"}})

    writing = asyncio.create_task(finish_writing())
    state = (await send_answer(client, headers, LONG_ANSWER)).json()
    await writing
    assert state["question"]["text"] == ready["question"]["question"]
    assert len(question_calls(fake_engine)) == 2, "no fresh write: it waited for the one being written"


async def test_without_the_write_ahead_in_time_a_fresh_question_is_written(
    client, database, headers, fake_engine, monkeypatch
):
    monkeypatch.setattr(interview_service, "AHEAD_WAIT_SECONDS", 0.3)
    await client.post("/interview", json={}, headers=headers)
    await database.interviews.update_one(
        {}, {"$set": {"ahead.status": "writing", "ahead.started_at": datetime.now(UTC)}}
    )
    state = (await send_answer(client, headers, LONG_ANSWER)).json()
    assert state["question"]["text"] == "Question 2?"
    assert question_calls(fake_engine)[1]["asking"] is None
    # A write that lands after it gave up changes nothing: the next one behind it is a new write.
    interview = await database.interviews.find_one({})
    assert interview["ahead"]["asking"] == "Question 2?"


async def test_a_late_write_ahead_never_replaces_the_question(
    client, database, headers, fake_engine, fake_claude
):
    await client.post("/interview", json={}, headers=headers)
    old_token = (await database.interviews.find_one({}))["ahead"]["token"]
    await send_answer(client, headers, LONG_ANSWER)
    before = await database.interviews.find_one({})
    await interview_service.write_ahead(database, fake_claude, before["_id"], old_token)
    after = await database.interviews.find_one({})
    assert after["current"] == before["current"] and after["ahead"] == before["ahead"]


async def test_a_written_ahead_question_never_lands_on_a_different_answer(
    client, database, headers, fake_engine
):
    await client.post("/interview", json={}, headers=headers)
    # Written behind another question than the one answered (a reload drew the question again, say).
    await database.interviews.update_one({}, {"$set": {"ahead.after": "another-question"}})
    await send_answer(client, headers, LONG_ANSWER)
    assert question_calls(fake_engine)[1]["asking"] is None


# The check itself.


async def test_the_check_keeps_a_skip_and_drops_a_short_or_unsure_answer_without_a_call():
    claude = FakeClaude()
    assert await ahead.still_fits(claude, asked="Q?", answer="", ahead="Next?")
    assert not await ahead.still_fits(claude, asked="Q?", answer="Nothing like that.", ahead="Next?")
    assert not await ahead.still_fits(
        claude, asked="Q?", answer="I don't know, I never really had anything like that happen", ahead="Next?"
    )
    assert claude.requests == []


@pytest.mark.parametrize("fits", [True, False])
async def test_the_check_asks_the_small_model_about_a_full_answer(fits):
    claude = FakeClaude([text_message(json.dumps({"fits": fits, "reason": "r"}))])
    assert await ahead.still_fits(claude, asked="Q?", answer=LONG_ANSWER, ahead="Next?") is fits
    [request] = claude.requests
    assert request["model"] == "claude-haiku-5-5"
    assert LONG_ANSWER in request["messages"][0]["content"] and "Next?" in request["messages"][0]["content"]


async def test_a_failed_check_writes_a_fresh_question():
    claude = FakeClaude([ValueError("unusable")])
    assert not await ahead.still_fits(claude, asked="Q?", answer=LONG_ANSWER, ahead="Next?")


# The interviewer's map of the member (Josef, 2026-12-09).


async def test_the_map_is_kept_with_the_interview_and_each_turn_keeps_its_entry(
    client, database, headers, fake_engine
):
    fake_engine.mapping = True
    await client.post("/interview", json={}, headers=headers)
    await send_answer(client, headers, LONG_ANSWER)  # question 2, written ahead with its map entry
    await send_answer(client, headers, LONG_ANSWER)  # question 3, likewise
    state = await send_answer(client, headers, LONG_ANSWER)  # question 4, written after its answer
    interview = await database.interviews.find_one({})
    # The fixed first question is on no entry; each written one keeps its own.
    assert [t.get("area") for t in interview["turns"]] == [None, "area 2", "area 3"]
    assert interview["current"]["area"] == "area 4"
    assert [e["name"] for e in interview["breadth"]] == ["area 2", "area 3", "area 4"]
    # Each question call gets the map from the question before.
    last = question_calls(fake_engine)[-1]
    assert [e.name for e in last["breadth"]] == ["area 2", "area 3"]
    # Private: none of it reaches the member.
    assert "breadth" not in state.text and "area 2" not in state.text
