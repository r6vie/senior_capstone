"""The Librarian's red pencil (L1): code checks, silence, caps and the notes route. No notebook since 2026-12-07."""

import asyncio
import json
from datetime import UTC, datetime

import pytest

from tests.fakes import FakeClaude, send_answer, send_skip, text_message
from tests.test_interview import SIGNUP, FakeEngine
from trove.ai.client import breaker
from trove.ai.scripted import ScriptedClaude
from trove.interview import ahead, engine, librarian, silence
from trove.interview import service as interview_service
from trove.interview.engine import Turn
from trove.interview.librarian import Context, Mark, _NewMark

# Unit checks, no database.


@pytest.mark.parametrize(
    ("text", "silent"),
    [
        ("My dad died last spring, and I took the semester off.", True),
        ("I sat with the family while he was dying.", True),
        ("We got divorced the year I started the job.", True),
        ("I came out to my parents that summer.", True),
        ("I miss my mom\u2019s lasagna, so I learned to make it.", False),
        ("We played death metal in the basement.", False),
        ("I'm dying to try the new lathe.", False),
        ("The terminal crashed and I diagnosed the bug in a day.", False),
        ("It came out fine in the end.", False),
    ],
)
def test_silence_is_about_the_subject_not_a_passing_word(text, silent):
    assert silence.is_silent(text) is silent


def test_the_librarian_only_reads_once_a_sentence_has_ended():
    assert librarian.nothing_to_read("I fixed the", "I fixed the printer twice over and over")
    assert not librarian.nothing_to_read("I fixed the printer", "I fixed the printer.")
    assert not librarian.nothing_to_read("One. Two", "One. Two. Three")
    assert librarian.nothing_to_read("same text.", "same text.")


@pytest.mark.parametrize(
    ("line", "problem"),
    [
        ("this one is great!", "exclamation"),
        ("we should talk.", '"we"'),
        ("slay.", "slang"),
        ("good next question.", "interview itself"),
        ("very spanish of you.", "heritage"),
        ("a salary would help.", "salary"),
        ("email me at jo (at) mail (dot) com", "contact details"),
        ("Says who?", "lowercase"),
        ("a very long note that goes on past the limit.", "characters"),
        ("a verb would help.", "copies an example"),
    ],
)
def test_every_line_is_checked(line, problem):
    problems = librarian.line_problems(line, limit=librarian.NOTE_CHARS, member_text="I fixed the press.")
    assert any(problem in p for p in problems), problems


def test_a_line_passes_when_it_keeps_the_rules():
    assert librarian.line_problems("says who?", limit=32, member_text="Everyone loved it.") == []
    # A capital is fine when the member wrote the word that way.
    assert librarian.line_problems("ask the PI.", limit=32, member_text="My PI said no.") == []
    # A sensitive word the member raised themselves can come back.
    assert librarian.line_problems("salary, then.", limit=32, member_text="I took a salary cut.") == []


TURNS = {
    1: "I rebuilt the intake form for the free clinic.",
    2: "The intake form had nine pages nobody read.",
}


def test_marks_are_anchored_to_the_answer():
    answer = "The van broke down, and the van came back."
    member = answer

    def check(**fields):
        mark = _NewMark(
            **{"move": "underline", "occurrence": 1, "note": "says who?", "tone": "tease"} | fields
        )
        return librarian.mark_problems(
            mark, answer=answer, earlier=["The van.", "That van again."], member_text=member
        )

    assert check(anchor="the van", occurrence=2) == []
    assert check(anchor="the van", occurrence=3)
    assert check(anchor="the truck")
    assert check(anchor="van", move="strike", note=None)
    # A note can't reach back for words from an earlier answer.
    assert check(anchor="van", note="that van again.")


def context(answer: str, **fields) -> Context:
    return Context(
        **{
            "question": "What did you change about the intake?",
            "question_number": 2,
            "setting": "the interview",
            "earlier": [Turn(question="What do people come to you for?", answer=TURNS[1], phase="sweep")],
            "silent_turns": [],
            "answer": answer,
            "pasted": False,
            "marks": [],
        }
        | fields
    )


def notes_reply(**fields) -> str:
    base = {"silent": False, "keep_marks": [], "marks": []}
    reply = base | fields
    reply["marks"] = [{"tone": "tease"} | mark for mark in reply["marks"]]
    return json.dumps(reply)


async def test_one_retry_with_the_broken_rules_then_bad_items_are_dropped():
    answer = TURNS[2]
    bad = {"move": "underline", "anchor": "eleven pages", "occurrence": 1, "note": "says who?"}
    good = {"move": "underline", "anchor": "nine pages", "occurrence": 1, "note": "a number would help."}
    claude = FakeClaude(
        [text_message(notes_reply(marks=[bad, good])), text_message(notes_reply(marks=[bad, good]))]
    )
    notes = await librarian.look(librarian.on_notes_model(claude), context(answer))
    assert [m.anchor for m in notes.marks] == ["nine pages"]
    first, retry = claude.requests
    assert first["model"] == librarian.NOTES_MODEL
    assert first["thinking"] == {"type": "adaptive"}
    assert first["output_config"]["effort"] == "low"
    # The system prompt and the per-question prefix are both cached.
    assert first["system"][0]["cache_control"] == {"type": "ephemeral"}
    assert first["messages"][0]["content"][0]["cache_control"] == {"type": "ephemeral"}
    assert "eleven pages" in retry["messages"][-1]["content"]
    assert retry["messages"][1]["role"] == "assistant"


async def test_the_quick_look_after_send_thinks_little_and_doesnt_retry():
    # It has to land while the next question is written, so bad items are just dropped.
    answer = TURNS[2]
    bad = {"move": "underline", "anchor": "eleven pages", "occurrence": 1, "note": "says who?"}
    good = {"move": "underline", "anchor": "nine pages", "occurrence": 1, "note": "a number would help."}
    claude = FakeClaude([text_message(notes_reply(marks=[bad, good]))])
    notes = await librarian.look(librarian.on_notes_model(claude), context(answer), quick=True)
    assert [m.anchor for m in notes.marks] == ["nine pages"]
    [only] = claude.requests
    # Haiku 5.5 refuses "disabled" thinking with a 400, so the quick look is adaptive at low effort.
    assert only["thinking"] == {"type": "adaptive"}
    assert only["output_config"]["effort"] == "low"
    assert only["max_tokens"] == librarian.QUICK_MAX_TOKENS


async def test_an_anchor_past_eight_words_is_cut_back_rather_than_lost():
    # The real notes model often quotes a 9-10 word anchor; the look after Send has no retry.
    answer = "I fix wobbly bed frames and printers on my floor sometimes, which takes more time."
    long = "I fix wobbly bed frames and printers on my floor sometimes"
    mark = {"move": "underline", "anchor": long, "occurrence": 1, "note": "the real job."}
    claude = FakeClaude([text_message(notes_reply(marks=[mark]))])
    notes = await librarian.look(claude, context(answer), quick=True)
    assert [m.anchor for m in notes.marks] == ["I fix wobbly bed frames and printers on"]

    # A cut that would point at an earlier copy of the same words is left alone, and dropped.
    twice = "The old van ran out of road again on Monday. Then the old van ran out of road again today."
    mark = {
        "move": "underline",
        "anchor": "the old van ran out of road again today",
        "occurrence": 1,
        "note": "x.",
    }
    trimmed = librarian._trim_anchors(
        librarian._Notes.model_validate_json(notes_reply(marks=[mark])), context(twice)
    )
    assert trimmed.marks[0].anchor == mark["anchor"]


async def test_caps_on_marks():
    answer = "The intake form had nine pages, nine fields, and nobody read the nine pages at all."
    marks = [
        {"move": "underline", "anchor": "nobody read", "occurrence": 1, "note": "says who?"},
        {"move": "note", "anchor": "nine fields", "occurrence": 1, "note": "a number, at last."},
        {"move": "underline", "anchor": "intake form", "occurrence": 1, "note": "says who?"},
        {"move": "underline", "anchor": "nine pages", "occurrence": 2, "note": "a number would help."},
        {"move": "underline", "anchor": "at all", "occurrence": 1, "note": "buried the lead."},
    ]
    claude = FakeClaude([text_message(notes_reply(marks=marks))])
    notes = await librarian.look(claude, context(answer))
    assert len(notes.marks) == librarian.MAX_MARKS_PER_ANSWER


async def test_each_mark_says_whether_it_teases_or_praises():
    answer = "I sat in on the clinic. The intake form had nine pages nobody read. I cut it to one."
    marks = [
        {
            "move": "underline",
            "anchor": "cut it to one",
            "occurrence": 1,
            "note": "the whole job.",
            "tone": "praise",
        },
        {"move": "strike", "anchor": "sat in", "occurrence": 1, "note": "sat.", "tone": "praise"},
    ]
    claude = FakeClaude([text_message(notes_reply(marks=marks))])
    notes = await librarian.look(claude, context(answer))
    # A struck word is always a tease.
    assert [(m.move, m.tone) for m in notes.marks] == [("underline", "praise"), ("strike", "tease")]


def test_dropped_mark_kinds_from_older_interviews_stop_showing():
    saved = [
        {"id": "m_1", "move": "circle", "anchor": "van", "occurrence": 1, "note": "tenure.", "count": 3},
        {"id": "m_2", "move": "back_cover", "anchor": "Nobody reads it.", "occurrence": 1, "note": None},
        {"id": "m_3", "move": "underline", "anchor": "nine pages", "occurrence": 1, "note": "says who?"},
    ]
    assert [(m.id, m.tone) for m in librarian.stored_marks(saved)] == [("m_3", "tease")]


async def test_the_model_can_declare_an_answer_silent():
    held = Mark(id="m_1", move="underline", anchor="intake form", occurrence=1, note="says who?")
    claude = FakeClaude([text_message(notes_reply(silent=True))])
    notes = await librarian.look(claude, context(TURNS[2], marks=[held]))
    assert notes.silent and notes.marks == []


async def test_earlier_silent_answers_are_masked_in_the_prompt():
    claude = FakeClaude([text_message(notes_reply())])
    await librarian.look(claude, context(TURNS[2], silent_turns=[1]))
    sent = claude.requests[0]["messages"][0]["content"][0]["text"]
    assert TURNS[1] not in sent and silence.MASKED in sent


def test_ids_are_stable_hashes():
    assert librarian.mark_id("underline", "Nine pages", 1) == librarian.mark_id("underline", "nine pages", 1)
    assert librarian.mark_id("underline", "nine pages", 1) != librarian.mark_id("underline", "nine pages", 2)


def test_marks_are_rubbed_out_when_their_words_go():
    gone = Mark(id="m", move="underline", anchor="nine pages", occurrence=1, note="says who?")
    kept = Mark(id="k", move="underline", anchor="intake form", occurrence=1, note="says who?")
    assert librarian.marks_that_hold([gone, kept], "The intake form had a few pages.") == [kept]


async def test_the_scripted_stand_in_writes_grounded_notes_for_free():
    notes = await librarian.look(ScriptedClaude(), context("The intake form had nine pages nobody read."))
    assert notes.added_marks
    assert all(
        librarian.occurrences("The intake form had nine pages nobody read.", m.anchor)
        for m in notes.added_marks
    )


# The notes route, on the test database.


@pytest.fixture
async def headers(client):
    await client.post("/auth/signup", json=SIGNUP)
    login = await client.post("/auth/login", json={"email": SIGNUP["email"], "password": SIGNUP["password"]})
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


@pytest.fixture
def librarian_engine(monkeypatch, fake_claude):
    fake = FakeEngine()
    for name in ("next_turn", "write_titles", "draft_book", "finish_book", "write_blurb"):
        monkeypatch.setattr(engine, name, getattr(fake, name))
    monkeypatch.setattr(ahead, "still_fits", fake.still_fits)
    return fake


async def start(client, headers) -> dict:
    state = (await client.post("/interview", json={}, headers=headers)).json()
    return state


async def post_notes(client, headers, state, text, previous="", shown=None):
    return await client.post(
        "/interview/notes",
        json={
            "question_id": state["question"]["question_id"],
            "text": text,
            "previous_text": previous,
            "shown": shown or [],
        },
        headers=headers,
    )


GOOD = {"move": "underline", "anchor": "nine pages", "occurrence": 1, "note": "a number would help."}


async def test_marks_are_kept_with_the_turn_and_there_is_no_notebook(
    client, database, headers, fake_claude, librarian_engine
):
    state = await start(client, headers)
    fake_claude.notes.append(text_message(notes_reply(marks=[GOOD])))
    reply = (await post_notes(client, headers, state, "The intake form had nine pages nobody read.")).json()
    assert reply["silent"] is False and "notebook" not in reply
    assert [m["anchor"] for m in reply["marks"]["add"]] == ["nine pages"]
    assert fake_claude.requests[-1]["model"] == librarian.NOTES_MODEL

    # One more word costs nothing: no model call (FakeClaude has no reply left), everything kept.
    shown = [reply["marks"]["add"][0]["id"]]
    again = await post_notes(
        client, headers, state, "The intake form had nine pages nobody read ever", shown=shown
    )
    assert again.status_code == 200, again.text
    assert again.json()["marks"]["keep"] == shown and again.json()["marks"]["erase"] == []

    saved = await send_answer(client, headers, "The intake form had nine pages nobody read.")
    interview = await database.interviews.find_one({})
    assert interview["turns"][0]["marks"][0]["anchor"] == "nine pages"
    assert "notebook" not in interview
    view = saved.json()["librarian"]
    assert view["turns"][0]["marks"][0]["note"] == "a number would help."
    assert "notebook" not in view


async def test_an_edited_mark_is_rubbed_out_and_the_next_look_never_hears_of_it(
    client, database, headers, fake_claude, librarian_engine
):
    # Josef, 2026-12-07: no credit. The member changed the words, so they addressed it.
    state = await start(client, headers)
    fake_claude.notes.append(text_message(notes_reply(marks=[GOOD])))
    first = "The intake form had nine pages nobody read."
    reply = (await post_notes(client, headers, state, first)).json()
    shown = [reply["marks"]["add"][0]["id"]]
    fake_claude.notes.append(text_message(notes_reply()))
    edited = "The intake form had one page, and people read it."
    again = (await post_notes(client, headers, state, edited, previous=first, shown=shown)).json()
    assert again["marks"] == {"keep": [], "add": [], "erase": shown}
    sent = json.dumps(fake_claude.requests[-1]["messages"])
    assert "a number would help" not in sent and "marks_whose_words_left" not in sent


async def test_a_silent_answer_is_never_sent_and_rubs_out_what_it_had(
    client, database, headers, fake_claude, librarian_engine
):
    state = await start(client, headers)
    fake_claude.notes.append(text_message(notes_reply(marks=[GOOD])))
    reply = (await post_notes(client, headers, state, "The intake form had nine pages nobody read.")).json()
    shown = [reply["marks"]["add"][0]["id"]]
    text = "The intake form had nine pages nobody read. Then my dad died that winter."
    quiet = (await post_notes(client, headers, state, text, shown=shown)).json()
    calls = len(fake_claude.requests)
    assert quiet["silent"] is True
    assert quiet["marks"] == {"keep": [], "add": [], "erase": shown}

    await send_answer(client, headers, text)
    interview = await database.interviews.find_one({})
    assert interview["turns"][0]["silent"] is True and "marks" not in interview["turns"][0]

    # On the next answer the silent one is masked, never sent.
    state = (await client.get("/interview", headers=headers)).json()
    fake_claude.notes.append(text_message(notes_reply()))
    await post_notes(client, headers, state, "I rebuilt the intake form for the free clinic.")
    sent = json.dumps(fake_claude.requests[calls:])
    assert "my dad died" not in sent and silence.MASKED in sent


async def test_notes_stop_calling_the_model_past_the_caps(
    client, database, headers, fake_claude, librarian_engine
):
    state = await start(client, headers)
    await database.interviews.update_one(
        {}, {"$set": {"current.librarian": {"marks": [], "calls": 8, "silent": False, "last_text": ""}}}
    )
    reply = await post_notes(client, headers, state, "The intake form had nine pages nobody read.")
    assert reply.status_code == 200 and fake_claude.requests == []

    await database.interviews.update_one(
        {}, {"$set": {"current.librarian.calls": 0, "notes_rate": {"since": datetime.now(UTC), "count": 200}}}
    )
    reply = await post_notes(client, headers, state, "The intake form had nine pages nobody ever read.")
    assert reply.status_code == 200 and fake_claude.requests == []


async def test_notes_for_a_question_that_isnt_waiting_are_409(client, headers, librarian_engine):
    await start(client, headers)
    reply = await client.post(
        "/interview/notes", json={"question_id": "old", "text": "x y z"}, headers=headers
    )
    assert reply.status_code == 409


async def test_a_failed_notes_call_adds_nothing_and_is_not_an_error(
    client, headers, fake_claude, librarian_engine
):
    state = await start(client, headers)
    fake_claude.notes.append(text_message("not json"))
    reply = await post_notes(client, headers, state, "The intake form had nine pages nobody read.")
    assert reply.status_code == 200
    assert reply.json()["marks"]["add"] == []


async def test_the_next_question_reads_the_last_questions_own_threads(
    client, database, headers, fake_claude, librarian_engine
):
    # The question call keeps its own state: no look beside it feeds it (Josef, 2026-12-07).
    librarian_engine.threads_next = [
        engine.Thread(thread="the intake form", has_moment=True, missing="who signed it off")
    ]
    await start(client, headers)
    await send_answer(client, headers, "The intake form had nine pages nobody read.")
    interview = await database.interviews.find_one({})
    assert interview["threads"] == [
        {"thread": "the intake form", "has_moment": True, "missing": "who signed it off", "quote": ""}
    ]
    await send_answer(client, headers, "I cut it to one page.")
    last = [call for name, call in librarian_engine.calls if name == "next_turn"][-1]
    assert last["threads"] == [
        engine.Thread(thread="the intake form", has_moment=True, missing="who signed it off")
    ]
    assert "notebook" not in last


async def test_nothing_from_the_librarian_goes_to_the_draft_or_under_the_title(
    client, database, headers, fake_claude, librarian_engine
):
    from tests.fakes import choose_and_wait, finish_and_wait

    state = await start(client, headers)
    fake_claude.notes.append(text_message(notes_reply(marks=[GOOD])))
    await post_notes(client, headers, state, "The intake form had nine pages nobody read.")
    await send_answer(client, headers, "The intake form had nine pages nobody read.")
    for n in range(8):
        await send_answer(client, headers, f"Answer {n}.")
    # The Librarian closes: the only way the interview ends.
    librarian_engine.ready_next = True
    await send_answer(client, headers, "Answer 8.")
    await finish_and_wait(client, headers)
    drafted = next(call for name, call in librarian_engine.calls if name == "draft_book")
    assert "clips" not in drafted

    # No line from the Librarian under the title (Josef, 2026-12-07): choosing calls nothing on the notes model.
    asked = len(fake_claude.requests)
    await choose_and_wait(client, headers, 0)
    assert all(r["model"] != librarian.NOTES_MODEL for r in fake_claude.requests[asked:])
    shown = (await client.get("/interview", headers=headers)).json()
    assert "sign_off" not in shown
    # The marks are hidden after the reveal, but never deleted.
    assert shown["librarian"] is None
    assert (await database.interviews.find_one({}))["turns"][0]["marks"]


async def test_the_eval_cases_run_end_to_end_on_the_scripted_stand_in():
    # Free: proves the tuning loop runs before any paid run, and that the server's own silence list
    # already catches every silent case without the model.
    from evals.librarian import _typed
    from evals.librarian.cases import CASES

    for case in CASES:
        typed = await _typed(ScriptedClaude(), case)
        assert typed["silent"] is (case["expect"] == "silent"), case["name"]


def test_a_prompt_example_with_one_word_swapped_is_still_a_copy():
    assert librarian.copies_an_example("the kettle is in every scene.")
    assert librarian.copies_an_example("the van is in every scene.")
    assert not librarian.copies_an_example("the van keeps getting upgrades.")
    assert "copies an example" in " ".join(
        librarian.line_problems("the toaster is in every scene.", limit=32, member_text="")
    )


# The final look on the answer as sent (the red pencil catching up after Send).


EMPTY_DELTA = {"keep": [], "add": [], "erase": []}


async def final_notes(client, headers, question_id: str) -> dict:
    response = await client.get(
        "/interview/notes/final", params={"question_id": question_id}, headers=headers
    )
    assert response.status_code == 200, response.text
    return response.json()


async def test_a_pasted_answer_gets_its_notes_after_send(
    client, database, headers, fake_claude, librarian_engine
):
    state = await start(client, headers)
    question_id = state["question"]["question_id"]
    # Pasted in one go: no look while typing ever saw it.
    fake_claude.notes.append(text_message(notes_reply(marks=[GOOD])))
    await send_answer(client, headers, "The intake form had nine pages nobody read.")
    assert any(r["model"] == librarian.NOTES_MODEL for r in fake_claude.requests)
    # The answer comes back without waiting for the look (its question may be ready at once); the interview
    # carries the marks once the look is done, for a client that never asks.
    later = (await client.get("/interview", headers=headers)).json()
    assert later["librarian"]["turns"][0]["marks"][0]["anchor"] == "nine pages"

    final = await final_notes(client, headers, question_id)
    assert final["status"] == "done" and final["silent"] is False and "notebook" not in final
    assert [m["anchor"] for m in final["marks"]["add"]] == ["nine pages"]
    interview = await database.interviews.find_one({})
    assert interview["notes_rate"]["count"] == 1


async def test_no_final_look_when_the_words_were_already_read(
    client, database, headers, fake_claude, librarian_engine
):
    state = await start(client, headers)
    text = "The intake form had nine pages nobody read."
    fake_claude.notes.append(text_message(notes_reply(marks=[GOOD])))
    await post_notes(client, headers, state, text)
    calls = len(fake_claude.requests)
    await send_answer(client, headers, text)
    assert not any(r["model"] == librarian.NOTES_MODEL for r in fake_claude.requests[calls:])
    assert (await final_notes(client, headers, state["question"]["question_id"]))["status"] == "none"


async def test_a_failed_final_look_never_fails_the_answer(
    client, database, headers, fake_claude, librarian_engine
):
    state = await start(client, headers)
    # No notes reply queued: the look fails, and the next question comes all the same.
    response = await send_answer(client, headers, "The intake form had nine pages nobody read.")
    assert response.status_code == 200, response.text
    assert response.json()["question"]["text"] == "Question 2?"
    assert (await final_notes(client, headers, state["question"]["question_id"]))["status"] == "none"
    assert "marks" not in (await database.interviews.find_one({}))["turns"][0]


async def test_right_after_an_away_the_next_question_goes_before_the_final_look(
    client, database, headers, fake_claude, librarian_engine, monkeypatch
):
    """After an away one call goes through as the probe and the rest are held back. If the look took it, the
    question would fail although the Librarian is back, so the two don't run side by side then."""
    state = await start(client, headers)
    order = []
    asking, looking = interview_service.next_after_answer, interview_service.final_look

    async def ask(*args, **kwargs):
        order.append("question starts")
        await asyncio.sleep(0.02)
        result = await asking(*args, **kwargs)
        order.append("question done")
        return result

    async def look(*args, **kwargs):
        order.append("look starts")
        return await looking(*args, **kwargs)

    monkeypatch.setattr(interview_service, "next_after_answer", ask)
    monkeypatch.setattr(interview_service, "final_look", look)
    breaker.trip("outage")
    breaker.until = 0.0  # The hold is over: the next call through is the probe.
    fake_claude.notes.append(text_message(notes_reply(marks=[GOOD])))
    response = await send_answer(client, headers, "The intake form had nine pages nobody read.")
    assert response.status_code == 200, response.text
    assert order == ["question starts", "question done", "look starts"]
    assert (await final_notes(client, headers, state["question"]["question_id"]))["status"] == "done"


async def test_a_final_look_that_goes_silent_rubs_the_answer_out(
    client, database, headers, fake_claude, librarian_engine
):
    state = await start(client, headers)
    fake_claude.notes.append(text_message(notes_reply(silent=True)))
    await send_answer(client, headers, "The intake form had nine pages nobody read.")
    final = await final_notes(client, headers, state["question"]["question_id"])
    assert final["status"] == "done" and final["silent"] is True
    turn = (await database.interviews.find_one({}))["turns"][0]
    assert turn["silent"] is True and "marks" not in turn


async def test_final_notes_are_none_for_a_skip_or_an_unknown_question(
    client, headers, fake_claude, librarian_engine
):
    state = await start(client, headers)
    calls = len(fake_claude.requests)
    await send_skip(client, headers)
    assert len(fake_claude.requests) == calls
    assert (await final_notes(client, headers, state["question"]["question_id"]))["status"] == "none"
    assert (await final_notes(client, headers, "not-a-question"))["status"] == "none"


async def test_final_notes_wait_for_a_look_still_running(
    client, database, headers, fake_claude, librarian_engine
):
    state = await start(client, headers)
    question_id = state["question"]["question_id"]
    await database.interviews.update_one(
        {},
        {"$set": {"final_look": {"question_id": question_id, "status": "running", "at": datetime.now(UTC)}}},
    )

    async def finish_later():
        await asyncio.sleep(0.4)
        done = {"silent": False, "marks": EMPTY_DELTA}
        await database.interviews.update_one(
            {}, {"$set": {"final_look.status": "done", "final_look.response": done}}
        )

    later = asyncio.create_task(finish_later())
    assert (await final_notes(client, headers, question_id))["status"] == "done"
    await later
