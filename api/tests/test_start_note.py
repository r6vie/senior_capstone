"""The Librarian's start for a checkout note (board CheckoutStart, Josef 2026-12-07): drawn only from the reader's
own book and the author's chapters, editable, a different start when asked again, and never for an unclaimed book."""

import json

import pytest

from tests.fakes import text_message
from tests.test_checkouts import book, member
from trove.ai.scripted import ScriptedClaude
from trove.books.unclaimed import book_id_of

URL = "/checkouts/start-note"


async def start(client, headers, book_id="book-of-maya", **extra):
    return await client.post(URL, json={"book_id": book_id, **extra}, headers=headers)


async def test_the_start_comes_from_both_books_and_nothing_else(client, database, fake_claude):
    await member(client, database, "Maya")
    _, sam = await member(client, database, "Sam")
    fake_claude.responses.append(
        text_message('{"note": "Your chapter read like it was about my bake sale.", "chapter_id": "c1"}')
    )
    response = await start(client, sam)
    assert response.status_code == 200
    assert response.json() == {
        "note": "Your chapter read like it was about my bake sale.",
        "chapter_title": "One thing",
        "from_your_book": True,
    }
    [request] = fake_claude.requests
    assert "Grounding" in request["system"] and "résumé" in request["system"]
    sent = json.loads(request["messages"][-1]["content"])
    assert sent == {
        "author_first_name": "Maya",
        "book_title": "Maya's book",
        "author_chapters": [{"id": "c1", "title": "One thing", "text": "About it."}],
        "reader_book": {"title": "Sam's book", "chapters": [{"title": "One thing", "text": "About it."}]},
    }
    # Nothing is saved.
    assert await database.checkouts.count_documents({}) == 0


async def test_without_a_book_on_the_shelf_only_the_author_s_chapters_go(client, database, fake_claude):
    await member(client, database, "Maya")
    sam_id, sam = await member(client, database, "Sam")
    await database.books.update_one({"author_id": sam_id}, {"$set": {"status": "draft"}})
    fake_claude.responses.append(
        text_message('{"note": "I would like to learn how you did this.", "chapter_id": "x"}')
    )
    response = await start(client, sam)
    # An id that isn't one of her chapters names none.
    assert (response.json()["chapter_title"], response.json()["from_your_book"]) == (None, False)
    assert "reader_book" not in json.loads(fake_claude.requests[0]["messages"][-1]["content"])


async def test_try_another_sends_what_to_avoid(client, database, fake_claude):
    await member(client, database, "Maya")
    _, sam = await member(client, database, "Sam")
    fake_claude.responses.append(text_message('{"note": "Another angle.", "chapter_id": "c1"}'))
    response = await start(client, sam, avoid=["The first start."])
    assert response.status_code == 200
    assert json.loads(fake_claude.requests[0]["messages"][-1]["content"])["avoid"] == ["The first start."]
    assert (await start(client, sam, avoid=["a", "b", "c", "d"])).status_code == 422


@pytest.mark.parametrize(
    "reply",
    [
        text_message("not json"),
        text_message('{"note": ""}'),
        text_message('{"note": "' + "x" * 601 + '"}'),
        text_message("", stop_reason="refusal"),
    ],
)
async def test_a_start_that_doesn_t_come_says_so(client, database, fake_claude, reply):
    await member(client, database, "Maya")
    _, sam = await member(client, database, "Sam")
    fake_claude.responses.append(reply)
    response = await start(client, sam)
    assert (response.status_code, response.json()["detail"]) == (503, "I couldn't write a start just now.")


async def test_no_start_for_your_own_book_an_unclaimed_one_or_none(client, database, fake_claude):
    _, maya = await member(client, database, "Maya")
    assert (await start(client, maya)).status_code == 409
    unclaimed = book_id_of("rosa")
    await database.books.insert_one(
        book(unclaimed, f"unclaimed-{unclaimed}", unclaimed=True, unclaimed_key="rosa", title="Rosa's book")
    )
    refused = await start(client, maya, unclaimed)
    assert (refused.status_code, "hasn't joined" in refused.json()["detail"]) == (409, True)
    assert (await start(client, maya, "no-such-book")).status_code == 404
    assert fake_claude.requests == []


async def test_starts_are_rate_limited(client, database, fake_claude):
    await member(client, database, "Maya")
    _, sam = await member(client, database, "Sam")
    for _ in range(20):
        fake_claude.responses.append(text_message('{"note": "A start.", "chapter_id": "c1"}'))
        assert (await start(client, sam)).status_code == 200
    assert (await start(client, sam)).status_code == 429


async def test_free_local_runs_write_a_start_from_the_titles_alone():
    claude = ScriptedClaude()
    payload = {
        "author_first_name": "Maya",
        "book_title": "Maya's book",
        "author_chapters": [
            {"id": "c1", "title": "Queues", "text": "..."},
            {"id": "c2", "title": "Tables", "text": "..."},
        ],
        "reader_book": {"title": "Bake sales", "chapters": []},
    }
    from trove.ai.prompts import load_prompt

    first = await claude.create(
        system=load_prompt("checkouts/start"),
        max_tokens=600,
        messages=[{"role": "user", "content": json.dumps(payload)}],
    )
    reply = json.loads(first.content[0].text)
    assert reply["chapter_id"] == "c1" and "Bake sales" in reply["note"]
    payload["avoid"] = [reply["note"]]
    second = await claude.create(
        system=load_prompt("checkouts/start"),
        max_tokens=600,
        messages=[{"role": "user", "content": json.dumps(payload)}],
    )
    assert json.loads(second.content[0].text)["chapter_id"] == "c2"
