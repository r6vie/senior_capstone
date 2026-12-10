"""My book's Librarian block: the next question drawn ahead of time, and an answer typed on My book that
opens the round (GET /interview/next-question, POST /interview/answers)."""

import pytest

from tests.fakes import text_message
from tests.test_growing_books import NEW_ANSWER, member, next_question, prompt_text, shelve_book
from trove.books import service as books


@pytest.fixture
async def author(client, database):
    person = await member(client, "author@case.edu")
    person["book"] = await shelve_book(database, person["id"])
    return person


async def get_next(client, person) -> dict | None:
    response = await client.get("/interview/next-question", headers=person["headers"])
    assert response.status_code == 200, response.text
    return response.json()


async def test_a_shelved_book_draws_the_next_rounds_first_question_once(
    client, database, author, fake_claude
):
    fake_claude.responses.append(next_question("What did the lab teach you about inventory?"))
    shown = await get_next(client, author)
    assert shown == {
        "question_id": shown["question_id"],
        "question": "What did the lab teach you about inventory?",
        "round_open": False,
    }
    # The same material as the round's own first question, and the round isn't open yet.
    assert "<new_round>\n</new_round>" in prompt_text(fake_claude.requests[0])
    interview = await database.interviews.find_one({"user_id": author["id"]})
    assert interview["stage"] == "done" and interview["current"] is None
    # A revisit costs nothing.
    assert await get_next(client, author) == shown
    assert len(fake_claude.requests) == 1


async def test_a_changed_book_draws_again(client, database, author, fake_claude):
    fake_claude.responses += [next_question("First?"), next_question("Second?")]
    first = await get_next(client, author)
    await books.edit_book(database, author["id"], title="A New Title")
    second = await get_next(client, author)
    assert second["question"] == "Second?" and second["question_id"] != first["question_id"]


async def test_a_design_or_a_trip_off_the_shelf_keeps_the_question(client, database, author, fake_claude):
    fake_claude.responses.append(next_question("First?"))
    first = await get_next(client, author)
    design = (await database.books.find_one({"_id": author["book"]["_id"]})).get("design")
    await books.edit_book(
        database,
        author["id"],
        design="watercolor/hills" if design != "watercolor/hills" else "watercolor/lake",
    )
    await books.take_off_shelf(database, author["id"])
    assert await get_next(client, author) == first
    await books.put_back_on_shelf(database, author["id"])
    assert await get_next(client, author) == first
    assert len(fake_claude.requests) == 1


async def test_answering_it_on_my_book_opens_the_round_with_that_answer(
    client, database, author, fake_claude
):
    fake_claude.responses.append(next_question("What did the lab teach you?"))
    shown = await get_next(client, author)
    fake_claude.responses.append(next_question("And after the six weeks?"))
    response = await client.post(
        "/interview/answers",
        json={"answer": NEW_ANSWER, "question_id": shown["question_id"]},
        headers=author["headers"],
    )
    assert response.status_code == 200, response.text
    state = response.json()
    assert state["stage"] == "adding"
    assert state["question"]["text"] == "And after the six weeks?"
    interview = await database.interviews.find_one({"user_id": author["id"]})
    assert interview["round_start"] == 1 and interview["next_round"] is None
    assert interview["turns"][1]["question"] == "What did the lab teach you?"
    assert interview["turns"][1]["answer"] == NEW_ANSWER
    # The following question was written from the answer, which is in the round.
    assert NEW_ANSWER in prompt_text(fake_claude.requests[-1])


async def test_a_lost_reply_resent_is_already_saved(client, author, fake_claude):
    fake_claude.responses += [next_question("First?"), next_question("Next?")]
    shown = await get_next(client, author)
    body = {"answer": NEW_ANSWER, "question_id": shown["question_id"]}
    await client.post("/interview/answers", json=body, headers=author["headers"])
    again = await client.post("/interview/answers", json=body, headers=author["headers"])
    assert again.status_code == 409 and again.json()["already_saved"] is True


async def test_an_open_round_shows_its_waiting_question_without_a_call(client, author, fake_claude):
    fake_claude.responses.append(next_question("Waiting?"))
    opened = (await client.post("/interview/reopen", headers=author["headers"])).json()
    shown = await get_next(client, author)
    assert shown == {
        "question_id": opened["question"]["question_id"],
        "question": "Waiting?",
        "round_open": True,
    }
    assert len(fake_claude.requests) == 1


async def test_continuing_without_answering_asks_the_drawn_question(client, author, fake_claude):
    fake_claude.responses.append(next_question("Drawn?"))
    shown = await get_next(client, author)
    opened = (await client.post("/interview/reopen", headers=author["headers"])).json()
    assert opened["question"]["question_id"] == shown["question_id"]
    assert opened["question"]["text"] == "Drawn?"
    assert len(fake_claude.requests) == 1


async def test_an_answer_to_the_question_seen_counts_even_after_an_edit(
    client, database, author, fake_claude
):
    # Josef, 2026-12-07: the answer is to the question the member saw; only the next visit draws again.
    fake_claude.responses.append(next_question("Seen?"))
    shown = await get_next(client, author)
    await books.edit_book(database, author["id"], title="A New Title")
    fake_claude.responses.append(next_question("Following?"))
    response = await client.post(
        "/interview/answers",
        json={"answer": NEW_ANSWER, "question_id": shown["question_id"]},
        headers=author["headers"],
    )
    assert response.status_code == 200, response.text
    assert response.json()["question"]["text"] == "Following?"
    interview = await database.interviews.find_one({"user_id": author["id"]})
    assert interview["turns"][1]["question"] == "Seen?" and interview["turns"][1]["answer"] == NEW_ANSWER


async def test_an_unknown_question_id_changes_nothing(client, database, author, fake_claude):
    fake_claude.responses.append(next_question("Seen?"))
    await get_next(client, author)
    response = await client.post(
        "/interview/answers", json={"answer": NEW_ANSWER, "question_id": "made-up"}, headers=author["headers"]
    )
    assert response.status_code == 409 and response.json()["already_saved"] is False
    interview = await database.interviews.find_one({"user_id": author["id"]})
    assert interview["stage"] == "done" and len(interview["turns"]) == 1


async def test_no_shelved_book_no_call(client, database, fake_claude):
    newcomer = await member(client, "newcomer@case.edu")
    assert await get_next(client, newcomer) is None
    drafting = await member(client, "drafting@case.edu", first="Dee")
    await books.create_draft_book(
        database, author_id=drafting["id"], title="Draft", chapters=[], blurb="A draft."
    )
    assert await get_next(client, drafting) is None
    assert fake_claude.requests == []


async def test_changes_waiting_show_no_question(client, database, author, fake_claude):
    await database.interviews.update_one({"user_id": author["id"]}, {"$set": {"stage": "revising"}})
    assert await get_next(client, author) is None
    assert fake_claude.requests == []


async def test_without_ai_there_is_no_question_and_no_error(client, database, author):
    # No AI set up: no question, no error.
    assert await get_next(client, author) is None


async def test_a_failed_draw_is_not_kept(client, database, author, fake_claude):
    fake_claude.responses += [text_message("not json"), next_question("Second try?")]
    assert await get_next(client, author) is None
    assert (await database.interviews.find_one({"user_id": author["id"]})).get("next_round") is None
    assert (await get_next(client, author))["question"] == "Second try?"


async def test_a_seeded_book_with_no_interview_gets_a_question(client, database, fake_claude):
    seeded = await member(client, "seeded@case.edu", first="Sid")
    await shelve_book(database, seeded["id"])
    await database.interviews.delete_one({"user_id": seeded["id"]})
    fake_claude.responses.append(next_question("Seeded?"))
    assert (await get_next(client, seeded))["question"] == "Seeded?"


async def test_the_interview_says_when_a_drawn_question_is_waiting_without_drawing_one(
    client, database, author, fake_claude
):
    async def next_ready() -> bool:
        response = await client.get("/interview", headers=author["headers"])
        assert response.status_code == 200, response.text
        return bool(response.json() and response.json()["next_ready"])

    assert await next_ready() is False
    assert fake_claude.requests == []
    fake_claude.responses.append(next_question("First?"))
    await get_next(client, author)
    assert await next_ready() is True
    # A changed book's question is stale until it's drawn again.
    await books.edit_book(database, author["id"], title="A New Title")
    assert await next_ready() is False
    assert len(fake_claude.requests) == 1
