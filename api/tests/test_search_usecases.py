"""Search on a shelf like the real alumni books will make (evals/search/alumni.py): side details buried in one
chapter, unclaimed books, short typos, the word match handed to the Librarian, stage one's shortlist, slow calls
and failures."""

import asyncio
import json
from datetime import UTC, datetime

import pytest

from evals.search import alumni
from tests.fakes import FakeClaude, text_message
from tests.test_discovery import sign_in
from tests.test_growing_books import member, shelve_book
from tests.test_librarian_search import events
from trove.ai.prompts import load_prompt
from trove.discovery import ask, concepts, instant, search
from trove.discovery.service import refresh_search_concepts


@pytest.fixture(scope="module")
def books() -> list[dict]:
    return alumni.books(datetime.now(UTC))


@pytest.fixture(scope="module")
def index(books) -> instant.Index:
    return instant.Index(books)


@pytest.fixture(autouse=True)
def fresh_shelf():
    search.forget_shelf()
    yield
    search.forget_shelf()


def by_title(books, title) -> dict:
    return next(b for b in books if b["title"] == title)


def chapter_of(books, title, chapter_title) -> dict:
    return next(c for c in by_title(books, title)["chapters"] if c["title"] == chapter_title)


def first_titles(index, query, n=1) -> list[str]:
    return [r["book"]["title"] for r in index.search(query)][:n]


def reply(picks: list[dict], heading: str = "", decision: str = "answer") -> str:
    base = {"decision": decision, "kind": "choose", "question": "", "need_token": "", "options": []}
    return json.dumps({**base, "picks": picks, "heading": heading, "nearby": []})


def pick(chapter: dict, fit: str = "exact") -> dict:
    return {"chapter_id": chapter["id"], "fit": fit, "sentence": 1, "why": "Did it."}


async def collect(stream) -> list[dict]:
    return [event async for event in stream]


# The word match.


def test_a_side_detail_in_one_chapter_is_found_by_its_word(index):
    for query in ["lassi", "Lassi", "mango lassi", "🥭 lassi", '"lassi"']:
        assert first_titles(index, query) == [alumni.ALUM], query


def test_a_short_word_forgives_a_dropped_or_swapped_letter_but_not_a_changed_one(index):
    assert first_titles(index, "lasi") == [alumni.ALUM]
    assert first_titles(index, "lsasi") == [alumni.ALUM]
    # "lasi" is one changed letter from "last": that would make every "last" a match for a typo.
    assert "last" not in index._alternatives(instant.stem("lasi"))


def test_swapped_letters_in_a_name_count_as_one_edit(index):
    found = index.names("vikram desia")
    assert found is not None and [b["title"] for b, _ in found] == [alumni.DEVICE]
    assert found[0][1] is False


def test_a_word_whose_stem_is_a_common_word_is_still_searched(index):
    # "bees" stemmed to "be", a stop word, and the search asked for nothing.
    assert first_titles(index, "bees") == ["Case Interviews and Honey Jars"]
    assert instant.stem("bees") == instant.stem("bee") != "be"


def test_a_word_split_by_a_hyphen_or_space_is_the_word_a_book_wrote(index):
    joined = first_titles(index, "startup", 3)
    assert first_titles(index, "start-up", 3) == joined
    assert first_titles(index, "start up", 3) == joined
    # Two common words are never joined into a topic, even when a book wrote them as one ("mishti doi").
    assert "doi" not in instant._joined(instant.words("how do i get into consulting"), index.topic_words)


def test_employers_courses_and_places_are_searchable(index):
    assert first_titles(index, "McKinsey") == ["Case Interviews and Honey Jars"]
    assert first_titles(index, "Sherwin-Williams") == ["The Chemistry of Paint"]
    assert first_titles(index, "ENGR 145") == ["The Insole That Taught Me Engineering"]
    assert first_titles(index, "sao paulo") == ["Streets Are for People"]
    assert set(first_titles(index, "Progressive", 2)) == {
        "Leaving a Good Job for a Bad Idea",
        "Not Going to Medical School",
    }


def test_names_with_accents_and_apostrophes_match_plain_typing(index):
    for typed, title in [
        ("Tomas Ibanez", "The Insole That Taught Me Engineering"),
        ("zoe", "Case Interviews and Honey Jars"),
        ("oreilly", "Thrust, Drag and Early Mornings"),
        ("Lan Nguyen", "Counting What Matters"),
    ]:
        found = index.names(typed)
        assert found is not None and [b["title"] for b, _ in found] == [title], typed


def test_odd_input_is_safe(index):
    for typed in [".*(a+)+$", "'; DROP TABLE books; --", "🤖", "医療", "   ", "$where", "\\"]:
        index.search(typed)
        index.names(typed)
        ask.hints(index.books, typed)


# The Librarian.


async def test_the_word_match_is_handed_to_the_librarian(books):
    claude = FakeClaude(
        [text_message(reply([pick(chapter_of(books, *alumni.ALUM_LASSI))], "A lassi maker."))]
    )
    found = await collect(ask.librarian(claude, books, "lassi"))
    said = claude.requests[0]["messages"][0]["content"][1]["text"]
    assert "<word_match>" in said and chapter_of(books, *alumni.ALUM_LASSI)["id"] in said
    # The Librarian reads stage one's shortlist, not the whole shelf.
    read = ask.shortlist(instant.Index(books), books, "lassi")
    assert claude.requests[0]["messages"][0]["content"][0]["text"] == ask.catalog_text(read)
    assert alumni.ALUM in {b["title"] for b in read} and len(read) < len(books)
    assert [e["book_id"] for e in found if e["type"] == "pick"] == [by_title(books, alumni.ALUM)["_id"]]


async def test_no_word_match_sends_no_hint(books):
    claude = FakeClaude([text_message(reply([], "Nothing on the shelf fits that yet.", "nothing"))] * 2)
    # "grant" alone is too little of this need for the hand, so stage one reads more loosely and hints nothing.
    await collect(ask.librarian(claude, books, "deep sea diving grant"))
    assert "<word_match>" not in claude.requests[0]["messages"][0]["content"][1]["text"]


def test_the_prompt_says_a_side_detail_is_an_exact_pick():
    prompt = load_prompt("discovery/ask")
    # The principle, not an eval's example (Josef, 2026-12-08: personality, not rules): a side detail counts.
    assert "<word_match>" in prompt and "side details are real parts of a life" in prompt


class _Hanging:
    """A client whose stream never finishes."""

    async def stream(self, **params):
        yield '{"decision": "answer", "kind": "choose", '
        await asyncio.sleep(60)


async def test_a_call_that_hangs_ends_as_a_failure(books, monkeypatch):
    monkeypatch.setattr(ask, "CALL_SECONDS", 0.2)
    found = await asyncio.wait_for(collect(ask.librarian(_Hanging(), books, "lassi")), 5)
    assert found[-1]["type"] == "done" and found[-1]["failed"] and found[-1]["decision"] == "nothing"
    # The word match still went out first: it is the results while the Librarian is away.
    assert by_title(books, alumni.ALUM)["_id"] in found[0]["book_ids"]


async def test_a_heading_over_one_book_never_speaks_of_several(books):
    one = [pick(chapter_of(books, *alumni.FOUNDING))]
    for heading in ["Two authors who built medical companies.", "These founders built things.", "x"]:
        claude = FakeClaude([text_message(reply(one, heading))])
        found = await collect(ask.librarian(claude, books, "I want to start a medical startup"))
        assert not [e for e in found if e["type"] == "heading"], heading
    assert ask._honest_heading("This founder started a device company.", [{"match": "exact"}])


async def test_stage_one_reads_at_most_the_setting_and_the_best_first(books, monkeypatch):
    monkeypatch.setattr(ask, "search_settings", lambda: {"librarian_reads": 3})
    claude = FakeClaude(
        [text_message(reply([pick(chapter_of(books, *alumni.FOUNDING))], "A device founder."))]
    )
    found = await collect(ask.librarian(claude, books, "I want to start a medical startup"))
    shelf = claude.requests[0]["messages"][0]["content"][0]["text"]
    read = json.loads(shelf.removeprefix("<shelf>\n").removesuffix("\n</shelf>"))
    assert len(read) == 3 and by_title(books, alumni.DEVICE)["_id"] in {b["book_id"] for b in read}
    # The first look never costs a call of its own: one search, one call.
    assert len(claude.requests) == 1
    assert [e["book_id"] for e in found if e["type"] == "pick"] == [by_title(books, alumni.DEVICE)["_id"]]


def test_a_name_never_depends_on_concepts(books):
    # Concepts are words for a chapter's topic. A name is matched on the author's name alone.
    index = instant.Index(books, concepts={c["id"]: "vikram desai" for b in books for c in b["chapters"]})
    assert [b["title"] for b, _ in index.names("Vikram Desai")] == [alumni.DEVICE]


async def test_a_failure_shows_the_word_match_and_says_failed(client, database, books, fake_claude):
    await database.books.insert_many([dict(b) for b in books])
    _, headers = await sign_in(client)
    fake_claude.responses.append(text_message("not json"))
    response = await client.post("/discovery/librarian", json={"need": "lassi"}, headers=headers)
    found = events(response)
    assert found[0]["book_ids"][0] == by_title(books, alumni.ALUM)["_id"]
    assert found[-1] == {"type": "done", "decision": "nothing", "failed": True}
    assert not [e for e in found if e["type"] in ("heading", "try")]


# Unclaimed books, through the routes.


async def test_unclaimed_books_are_in_the_hand_and_the_librarians_picks(client, database, books, fake_claude):
    await database.books.insert_many([dict(b) for b in books])
    _, headers = await sign_in(client)
    alum, founder = by_title(books, alumni.ALUM), by_title(books, alumni.DEVICE)
    assert alum["unclaimed"] and alum["author_id"].startswith("unclaimed-")
    hand = (await client.get("/discovery/words", params={"q": "lassi "}, headers=headers)).json()
    assert hand["book_ids"][0] == alum["_id"]
    named = (await client.get("/discovery/words", params={"q": "Vikram Desai"}, headers=headers)).json()
    assert named["book_ids"] == [founder["_id"]]
    fake_claude.responses.append(
        text_message(reply([pick(chapter_of(books, *alumni.FOUNDING))], "A founder."))
    )
    response = await client.post(
        "/discovery/librarian", json={"need": "I want to start a medical startup"}, headers=headers
    )
    found = events(response)
    assert [e["book_id"] for e in found if e["type"] == "pick"] == [founder["_id"]]
    assert found[-1] == {"type": "done", "decision": "answer"}


async def test_a_need_longer_than_the_field_is_refused_before_any_call(client, database, books, fake_claude):
    await database.books.insert_many([dict(b) for b in books])
    _, headers = await sign_in(client)
    response = await client.post("/discovery/librarian", json={"need": "x" * 301}, headers=headers)
    assert response.status_code == 422 and not fake_claude.requests


async def test_a_shelf_of_one_book(books):
    founder = by_title(books, alumni.ALUM)
    claude = FakeClaude(
        [text_message(reply([pick(chapter_of(books, *alumni.ALUM_LASSI))], "A lassi maker."))]
    )
    found = await collect(ask.librarian(claude, [founder], "lassi"))
    assert [e["book_id"] for e in found if e["type"] == "pick"] == [founder["_id"]]
    # The only book is the searcher's own: nothing to show, and no call made.
    silent = FakeClaude([])
    found = await collect(ask.librarian(silent, [founder], "lassi", asker_id=founder["author_id"]))
    assert found[-1]["decision"] == "nothing" and not silent.requests


# Search concepts follow a book's words: publish, edit, revision, undo (discovery/concepts.py).


@pytest.fixture
def concepts_on(monkeypatch):
    monkeypatch.setattr(concepts, "ON_EDIT", True)
    return concepts


def concepts_reply(book: dict, words: str = "supply chain") -> object:
    return text_message(
        json.dumps(
            {
                "chapters": [
                    {"chapter_id": c["id"], "concepts": [{"text": words, "sentence": 1}]}
                    for c in book["chapters"]
                ]
            }
        )
    )


async def test_an_edited_chapter_gets_new_concepts_and_autosave_waits(
    client, database, fake_claude, concepts_on
):
    person = await member(client, "author@case.edu")
    await shelve_book(database, person["id"])
    book = await database.books.find_one({"author_id": person["id"]})
    first = book["chapters"][0]["id"]
    fake_claude.responses.append(concepts_reply(book))
    edited = await client.patch(
        f"/books/me/chapters/{first}",
        json={"text": "I ran the schedule nobody else would touch."},
        headers=person["headers"],
    )
    assert edited.status_code == 200
    stored = await database.search_concepts.find_one({"_id": book["_id"]})
    book = await database.books.find_one({"_id": book["_id"]})
    assert concepts_on.current(stored, book)[first] == ["supply chain"]
    assert stored["chapters"][first]["cites"] == [1] and "edited_at" not in stored

    # Autosave a moment later: no call now. The chapter is marked, and its old concepts stop counting at once.
    calls = len(fake_claude.requests)
    await client.patch(
        f"/books/me/chapters/{first}",
        json={"text": "I ran the schedule nobody wanted."},
        headers=person["headers"],
    )
    assert len(fake_claude.requests) == calls
    stored = await database.search_concepts.find_one({"_id": book["_id"]})
    book = await database.books.find_one({"_id": book["_id"]})
    assert "edited_at" in stored and first not in concepts_on.current(stored, book)

    # Not yet quiet: the sweep leaves it. Quiet a minute: the sweep writes it.
    assert await concepts_on.sweep(database, fake_claude) == 0
    await database.search_concepts.update_one(
        {"_id": book["_id"]}, {"$set": {"edited_at": datetime(2026, 1, 1, tzinfo=UTC)}}
    )
    fake_claude.responses.append(concepts_reply(book, "scheduling"))
    assert await concepts_on.sweep(database, fake_claude) == 1
    stored = await database.search_concepts.find_one({"_id": book["_id"]})
    assert concepts_on.current(stored, book)[first] == ["scheduling"] and "edited_at" not in stored


async def test_a_failed_expansion_leaves_the_book_for_the_sweep(client, database, fake_claude, concepts_on):
    person = await member(client, "author@case.edu")
    await shelve_book(database, person["id"])
    book = await database.books.find_one({"author_id": person["id"]})
    fake_claude.responses.append(text_message("not json"))
    assert not await concepts_on.refresh(database, fake_claude, book["_id"])
    stored = await database.search_concepts.find_one({"_id": book["_id"]})
    assert "edited_at" in stored and concepts_on.stale(stored, book)
    # Without AI nothing is called, and nothing fails.
    await refresh_search_concepts(database, None, person["id"])


async def test_a_book_another_worker_is_expanding_is_left_to_it(client, database, fake_claude, concepts_on):
    person = await member(client, "author@case.edu")
    await shelve_book(database, person["id"])
    book = await database.books.find_one({"author_id": person["id"]})
    # Another API worker claimed it a moment ago: no second call, only a mark for the sweep.
    await database.search_concepts.insert_one(
        {"_id": book["_id"], "author_id": person["id"], "expanding_at": datetime.now(UTC)}
    )
    assert not await concepts_on.refresh(database, fake_claude, book["_id"], waited=True)
    assert not fake_claude.requests
    stored = await database.search_concepts.find_one({"_id": book["_id"]})
    assert "edited_at" in stored
    # A claim whose worker died lapses, and the sweep's call goes ahead and clears it.
    await database.search_concepts.update_one(
        {"_id": book["_id"]}, {"$set": {"expanding_at": datetime(2026, 1, 1, tzinfo=UTC)}}
    )
    fake_claude.responses.append(concepts_reply(book))
    assert await concepts_on.refresh(database, fake_claude, book["_id"], waited=True)
    stored = await database.search_concepts.find_one({"_id": book["_id"]})
    assert "expanding_at" not in stored and "edited_at" not in stored
