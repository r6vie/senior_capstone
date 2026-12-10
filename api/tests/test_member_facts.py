"""A member's hidden search facts, read from their résumé and their own answers (interview/facts.py): kept, handed to
their book's search record, and never shown or written into the book (Josef, 2026-12-09)."""

import base64

import pytest

from tests.fakes import send_answer
from tests.test_growing_books import NEW_ANSWER, Recording, first_interview, member
from tests.test_interview import minimal_pdf
from trove.ai import scripted
from trove.ai.client import get_claude
from trove.main import app

RESUME_FACTS = {
    "organizations": ["Brindle Foods"],
    "fields": ["food"],
    "schools": [{"school": "Weatherhead School of Management", "degree": "MBA", "year": 2019}],
    "city": "Columbus",
    "stage": None,
}
ANSWER_FACTS = {
    "organizations": ["The dining hall"],
    "fields": ["operations"],
    "schools": [],
    "city": None,
    "stage": "idea",
}


@pytest.fixture(autouse=True)
def demo_ai():
    """The free scripted Librarian for every step, as the growing-books tests use it."""
    claude = Recording()
    app.dependency_overrides[get_claude] = lambda: claude
    yield
    app.dependency_overrides.pop(get_claude, None)


@pytest.fixture
def reads_facts(monkeypatch):
    """Facts by what's read: the résumé's, or the answers'. Each read is counted."""
    reads = []

    def facts(text: str) -> dict:
        reads.append("resume" if 'kind="a résumé"' in text else "answers")
        return RESUME_FACTS if reads[-1] == "resume" else ANSWER_FACTS

    monkeypatch.setitem(scripted.REPLIES, "interview/facts", facts)
    return reads


async def search_record(database, user_id: str) -> dict | None:
    book = await database.books.find_one({"author_id": user_id})
    return await database.search_facts.find_one({"_id": book["_id"]})


async def test_resume_and_answer_facts_reach_the_books_search_record_and_the_resume_still_goes(
    client,
    database,
    reads_facts,
):
    person = await member(client, "facts@case.edu")
    pdf = base64.b64encode(
        minimal_pdf("Operations at Brindle Foods, Columbus. MBA, Weatherhead 2019")
    ).decode()
    await first_interview(client, person, pdf)
    assert sorted(reads_facts) == ["answers", "resume"]
    interview = await database.interviews.find_one({"user_id": person["id"]})
    assert interview["search_facts"]["resume"]["organizations"] == ["Brindle Foods"]
    assert interview["search_facts"]["interview"]["stage"] == "idea"
    assert await database.resume_texts.find_one({"_id": interview["_id"]}) is None
    record = await search_record(database, person["id"])
    assert record["by"]["resume"]["city"] == "Columbus" and record["by"]["interview"]["fields"] == [
        "operations"
    ]
    # Hidden: not in the book, and not in anything the author or a reader is sent.
    book = await database.books.find_one({"author_id": person["id"]})
    assert "Brindle" not in str(book)
    mine = await client.get("/interview/book", headers=person["headers"])
    shelf = await client.get(f"/books/{book['_id']}")
    for response in (mine, shelf, await client.get("/interview", headers=person["headers"])):
        assert "Brindle" not in response.text and "Columbus" not in response.text


async def test_a_round_of_adding_reads_the_answers_again(client, database, reads_facts):
    person = await member(client, "again@case.edu")
    await first_interview(client, person)
    assert reads_facts == ["answers"]
    await client.post("/interview/reopen", headers=person["headers"])
    await send_answer(client, person["headers"], NEW_ANSWER)
    await client.post("/interview/finish", headers=person["headers"])
    assert reads_facts == ["answers", "answers"]
    record = await search_record(database, person["id"])
    assert "resume" not in record["by"] and record["by"]["interview"]["stage"] == "idea"


async def test_facts_that_cant_be_read_never_hold_up_the_book(client, database, monkeypatch):
    def broken(_text: str) -> dict:
        raise RuntimeError("the facts read failed")

    monkeypatch.setitem(scripted.REPLIES, "interview/facts", broken)
    person = await member(client, "broken@case.edu")
    pdf = base64.b64encode(minimal_pdf("Operations at Brindle Foods")).decode()
    await first_interview(client, person, pdf)
    book = await database.books.find_one({"author_id": person["id"]})
    assert book["status"] == "on_shelf"
    interview = await database.interviews.find_one({"user_id": person["id"]})
    assert "search_facts" not in interview
    assert await database.resume_texts.find_one({"_id": interview["_id"]}) is None


async def test_a_new_book_gets_its_contents_lines_and_topics(client, database):
    person = await member(client, "lines@case.edu")
    await first_interview(client, person)
    book = await database.books.find_one({"author_id": person["id"]})
    assert all(chapter.get("contents_line") for chapter in book["chapters"])
    assert 1 <= len(book["ask_me_about"]) <= 4
    mine = (await client.get("/books/me", headers=person["headers"])).json()
    assert mine["ask_me_about"] == book["ask_me_about"] and mine["chapters"][0]["contents_line"]
