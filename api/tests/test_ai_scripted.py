import json
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from tests.fakes import choose_and_wait, finish_and_wait, send_answer, send_skip
from trove.ai import scripted
from trove.ai.client import describe_ai, get_claude, optional_claude, text_of
from trove.ai.prompts import load_prompt
from trove.ai.scripted import ScriptedClaude, ensure_scripted_allowed
from trove.core.config import get_settings
from trove.interview import engine
from trove.main import app

SIGNUP = {"email": "theo@case.edu", "password": "a-long-password", "first_name": "Theo", "last_name": "Park"}


@pytest.fixture
def scripted_ai():
    app.dependency_overrides[get_claude] = lambda: ScriptedClaude()
    yield
    app.dependency_overrides.pop(get_claude, None)


@pytest.fixture
async def headers(client):
    await client.post("/auth/signup", json=SIGNUP)
    login = await client.post("/auth/login", json={"email": SIGNUP["email"], "password": SIGNUP["password"]})
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


async def walk_to_shape(client, headers, answers: list[str]) -> dict:
    state = (await client.post("/interview", json={}, headers=headers)).json()
    for answer in answers:
        response = await send_answer(client, headers, answer)
        assert response.status_code == 200, response.text
        state = response.json()
    return state


async def test_a_whole_interview_walks_through_on_the_scripted_ai(client, database, headers, scripted_ai):
    state = await walk_to_shape(client, headers, scripted.THEO_ANSWERS)
    # Shape asks about a link, and never plays the answers back.
    assert state["question"]["phase"] == "shape"
    assert state["question"]["text"] == scripted.THEO_LINK
    assert "playback" not in state["question"]

    state = (await send_answer(client, headers, "Both were about fixing the timing, not the people.")).json()
    assert state["ready_for_reveal"] is True

    state = await finish_and_wait(client, headers)
    assert state["stage"] == "choosing"
    assert state["titles"][0]["title"] == "Check the slats first"

    book = await choose_and_wait(client, headers, 0)
    assert 3 <= len(book["chapters"]) <= 5
    said = " ".join(scripted.THEO_ANSWERS).casefold()
    for chapter in book["chapters"]:
        assert chapter["quotes"]
        assert all(quote.casefold() in said for quote in chapter["quotes"])

    first = book["chapters"][0]

    removed = await client.delete(f"/interview/book/chapters/{first['id']}", headers=headers)
    assert all(chapter["id"] != first["id"] for chapter in removed.json()["chapters"])

    shelved = (await client.post("/interview/book/shelve", headers=headers)).json()
    assert shelved["status"] == "on_shelf"


async def test_anything_typed_still_makes_a_grounded_book(client, headers, scripted_ai):
    answers = [
        f"I spent year {n} fixing the thing nobody else wanted to touch. More detail."
        for n in range(scripted.SHAPE_AFTER_ANSWERS)
    ]
    state = await walk_to_shape(client, headers, answers)
    assert state["question"] == {**state["question"], "phase": "shape", "text": scripted.LINK}
    await send_skip(client, headers)
    await client.post("/interview/finish", headers=headers)
    book = await choose_and_wait(client, headers, 1)
    for chapter in book["chapters"]:
        assert chapter["quotes"]
        assert all("fixing the thing" in quote for quote in chapter["quotes"])


async def test_thin_answers_get_a_new_angle_and_questions_never_repeat(client, headers, scripted_ai):
    state = await walk_to_shape(client, headers, ["Not sure.", "Honestly, no idea."])
    assert state["question"]["text"] == scripted.THIN_ANGLES[0].question

    seen = []
    for _ in range(5):
        seen.append(state["question"]["text"])
        state = (await send_answer(client, headers, "Dunno.")).json()
    assert len(seen) == len(set(seen))


async def test_a_skipped_question_never_comes_back(client, headers, scripted_ai):
    state = (await client.post("/interview", json={}, headers=headers)).json()
    seen = [state["question"]["text"]]
    for _ in range(10):
        state = (await send_skip(client, headers)).json()
        seen.append(state["question"]["text"])
    assert len(seen) == len(set(seen))


async def test_the_interview_has_sweep_then_dig(client, headers, scripted_ai):
    state = (await client.post("/interview", json={}, headers=headers)).json()
    phases = [state["question"]["phase"]]
    for answer in scripted.THEO_ANSWERS:
        state = (await send_answer(client, headers, answer)).json()
        phases.append(state["question"]["phase"])
    sweep = scripted.SWEEP_QUESTIONS
    assert phases[:sweep] == ["sweep"] * sweep
    assert set(phases[sweep:-1]) == {"dig"}
    assert phases[-1] == "shape"


async def test_a_thin_walk_asks_on_to_the_hard_stop_and_closes_there(client, database, headers, scripted_ai):
    # Thin answers can't ground a whole book, so the Librarian doesn't close on them early (no early finish,
    # Josef 2026-12-07); the hard stop at MAX_QUESTIONS ends it all the same.
    state = (await client.post("/interview", json={}, headers=headers)).json()
    for _ in range(engine.MAX_QUESTIONS - 1):
        state = (await send_answer(client, headers, "Not much, honestly, nothing that stands out.")).json()
        assert (state["can_finish"], state["ready_for_reveal"]) == (False, False)
    state = (await send_answer(client, headers, "Not much, honestly, nothing that stands out.")).json()
    assert (state["stage"], state["ready_for_reveal"], state["at_limit"]) == ("interviewing", True, False)


async def test_an_unknown_prompt_is_an_error_not_a_guess():
    with pytest.raises(ValueError):
        await ScriptedClaude().create(system="Who knows.", messages=[{"role": "user", "content": "Hi"}])


async def test_it_picks_the_reply_by_system_prompt():
    response = await ScriptedClaude().create(
        system=load_prompt("interview/blurb"), messages=[{"role": "user", "content": "Write it."}]
    )
    assert json.loads(text_of(response))["blurb"] == scripted.REMOVED_BLURB


def allowed(**changes):
    settings = {
        "ai_mode": "scripted",
        "environment": "development",
        "frontend_url": "http://127.0.0.1:5273",
        "api_url": "http://localhost:8100",
        "mongodb_database": "trove_dev_qc",
    }
    return SimpleNamespace(**{**settings, **changes})


def test_a_local_dev_setup_may_use_it():
    ensure_scripted_allowed(allowed())


@pytest.mark.parametrize(
    "changes",
    [
        {"environment": "production"},
        {"frontend_url": "https://trove.example.com"},
        {"api_url": "https://api.trove.example.com"},
        {"mongodb_database": "trove"},
    ],
)
def test_it_refuses_to_run_outside_dev(changes):
    with pytest.raises(RuntimeError):
        ensure_scripted_allowed(allowed(**changes))


def test_real_mode_is_never_blocked():
    ensure_scripted_allowed(allowed(ai_mode="real", environment="production"))


def test_get_claude_returns_the_stand_in_with_no_key(monkeypatch):
    monkeypatch.setattr(get_settings(), "ai_mode", "scripted")
    monkeypatch.setattr(get_settings(), "anthropic_api_key", "")
    monkeypatch.setattr(get_settings(), "environment", "development")
    monkeypatch.setattr(get_settings(), "frontend_url", "http://127.0.0.1:5173")
    monkeypatch.setattr(get_settings(), "api_url", "http://127.0.0.1:8000")
    monkeypatch.setattr(get_settings(), "mongodb_database", "trove_dev_qc")
    assert isinstance(get_claude(), ScriptedClaude)


def test_get_claude_refuses_outside_dev_with_the_reason(monkeypatch):
    monkeypatch.setattr(get_settings(), "ai_mode", "scripted")
    monkeypatch.setattr(get_settings(), "environment", "production")
    with pytest.raises(HTTPException) as refused:
        get_claude()
    assert refused.value.status_code == 503
    assert refused.value.detail == "AI_MODE=scripted is for development, not ENVIRONMENT=production."


def test_a_refused_stand_in_leaves_routes_that_work_without_ai_working(monkeypatch):
    monkeypatch.setattr(get_settings(), "ai_mode", "scripted")
    monkeypatch.setattr(get_settings(), "mongodb_database", "trove")
    request = SimpleNamespace(app=SimpleNamespace(dependency_overrides={}))
    assert optional_claude(request) is None


async def test_reading_the_interview_survives_a_refused_stand_in(client, headers, monkeypatch):
    app.dependency_overrides.pop(get_claude, None)
    monkeypatch.setattr(get_settings(), "ai_mode", "scripted")
    monkeypatch.setattr(get_settings(), "environment", "production")
    assert (await client.get("/interview", headers=headers)).status_code == 200
    started = await client.post("/interview", json={}, headers=headers)
    assert started.status_code == 503
    assert "ENVIRONMENT=production" in started.json()["detail"]


@pytest.mark.parametrize(
    ("changes", "says"),
    [
        ({"ai_mode": "scripted"}, "AI: scripted"),
        ({"ai_mode": "real", "anthropic_api_key": ""}, "AI: not set up. ANTHROPIC_API_KEY is empty"),
        (
            {"ai_mode": "real", "anthropic_api_key": "a-key", "anthropic_model": "claude-opus-5-5"},
            "AI: real (claude-opus-5-5)",
        ),
    ],
)
def test_the_startup_line_names_the_ai(changes, says):
    assert describe_ai(SimpleNamespace(**changes)).startswith(says)


async def walk_answers(client, headers, answers: list[str]) -> dict:
    state = (await client.post("/interview", json={}, headers=headers)).json()
    for answer in answers:
        state = (await send_answer(client, headers, answer)).json()
    return state


async def test_a_scripted_thin_pool_can_be_walked(client, headers, scripted_ai):
    answers = [*scripted.THEO_ANSWERS[:9], scripted.THIN_POOL]
    state = await walk_answers(client, headers, answers)
    # A pool of two after the titles makes a shorter book of two chapters, never more questions.
    state = await finish_and_wait(client, headers)
    assert state["stage"] == "choosing"
    book = await choose_and_wait(client, headers, 0)
    assert len(book["chapters"]) == 2


async def test_a_scripted_failure_of_the_next_question_works_once(client, headers, scripted_ai):
    state = (await client.post("/interview", json={}, headers=headers)).json()
    failed = await send_answer(client, headers, scripted.FAIL_NEXT)
    assert failed.status_code == 502
    state = (await client.post("/interview/question", headers=headers)).json()
    assert state["question"] is not None


async def test_a_scripted_failure_of_a_book_step_works_once(client, headers, scripted_ai):
    await walk_answers(client, headers, [*scripted.THEO_ANSWERS[:9], scripted.FAIL_BOOK])
    await client.post("/interview/finish", headers=headers)
    # The first look back retries on its own, and this time it works.
    assert (await client.get("/interview", headers=headers)).json()["step_status"] == "writing"
    assert (await client.get("/interview", headers=headers)).json()["stage"] == "choosing"
