"""Search facts: found by, never shown (trove/discovery/facts.py, docs/design/smart-search.md, "Search facts")."""

import copy
import json
from datetime import UTC, datetime

import pytest

from tests.fakes import text_message
from tests.test_discovery import sign_in
from tests.test_unclaimed_books import PERSON, seed_people
from trove.books import unclaimed
from trove.books.samples import sample_documents
from trove.discovery import ask, facts, instant, search

ACME = {
    "organizations": ["Quellwater Medical"],
    "fields": ["medtech"],
    "schools": [{"school": "Weatherhead School of Management", "degree": "MBA", "year": 2009}],
    "city": "Pittsburgh",
    "stage": "sold",
}


@pytest.fixture(autouse=True)
def fresh_shelf():
    search.forget_shelf()
    yield
    search.forget_shelf()


@pytest.fixture(scope="module")
def books() -> list[dict]:
    return sample_documents(datetime.now(UTC))


def with_facts(books: list[dict], title: str, found: dict) -> instant.Index:
    book = next(b for b in books if b["title"] == title)
    return instant.Index(
        books,
        facts={book["_id"]: facts.words(found, year=2026)},
        described={book["_id"]: facts.described(found)},
    )


def first(index: instant.Index, query: str) -> str | None:
    found = index.search(query)
    return found[0]["book"]["title"] if found else None


def top(index: instant.Index, query: str, n: int = 3) -> list[str]:
    return [r["book"]["title"] for r in index.search(query, n)]


# The words they're found by.


def test_a_class_year_is_said_every_way_and_makes_an_alumnus():
    said = facts.words(ACME, year=2026)
    for words in (
        "2009",
        "class of 2009",
        "09",
        "alumni",
        "Weatherhead",
        "MBA",
        "Quellwater",
        "exit",
        "acquired",
    ):
        assert words in said
    student = facts.words({"schools": [{"school": "Case School of Engineering", "year": 2028}]}, year=2026)
    assert "student" in student and "alumni" not in student


@pytest.mark.parametrize(
    "query",
    [
        "Quellwater",
        "quellwater medical",
        "Weatherhead class of 2009",
        "2009 MBA",
        "medical device",
        "sold a company in pittsburgh",
    ],
)
def test_a_book_is_found_by_its_facts(books, query):
    title = books[0]["title"]
    assert first(with_facts(books, title, ACME), query) == title, query


def test_a_field_finds_them_among_the_books_that_write_it(books):
    # "From Pre-Med to Product" writes "health tech", a near word: both are found.
    title = books[0]["title"]
    assert title in top(with_facts(books, title, ACME), "medtech founder")


def test_facts_find_no_book_without_them(books):
    assert first(instant.Index(books), "Quellwater") is None


def test_alumni_finds_those_with_a_class_year(books):
    title = books[3]["title"]
    index = with_facts(books, title, {"schools": [{"year": 2014}]})
    assert first(index, "alumni") == title
    assert first(index, "an alum") == title


def test_a_company_in_facts_is_a_topic_not_only_a_name(books):
    # "Ford" the company, even when an author is called Ford.
    named = copy.deepcopy(books)
    named[1]["author_name"] = "Dana Ford"
    title = named[2]["title"]
    index = with_facts(named, title, {"organizations": ["Ford"]})
    assert index.names("Ford") is None
    assert title in top(index, "Ford")


def test_ask_me_about_topics_are_searched(books):
    topics = copy.deepcopy(books)
    topics[4]["ask_me_about"] = ["Cap tables"]
    assert first(instant.Index(topics), "cap tables") == topics[4]["title"]


@pytest.mark.parametrize(
    ("written", "searched"),
    [
        ("We built a medical device for nurses.", "medtech"),
        ("I closed our seed round in March.", "fundraising"),
        ("Our biotechnology startup had four people.", "biotech"),
        ("The acquisition closed in June.", "acquired"),
        ("We raised money from two angels.", "seed round"),
    ],
)
def test_the_new_synonyms_and_phrases(books, written, searched):
    shelf = copy.deepcopy(books)
    shelf[5]["chapters"][0]["text"] = written
    assert first(instant.Index(shelf), searched) == shelf[5]["title"], (written, searched)


# Never shown.


def leaky_answer(chapter_id: str, why: str, heading: str = "This author has been there.") -> str:
    pick = {"chapter_id": chapter_id, "fit": "exact", "sentence": 1, "why": why}
    reply = {"decision": "answer", "kind": "choose", "question": "", "need_token": "", "options": []}
    return json.dumps({**reply, "picks": [pick], "heading": heading, "nearby": []})


async def run(claude, books, index, need) -> list[dict]:
    return [event async for event in ask.librarian(claude, books, need, index=index)]


async def test_the_librarian_reads_the_facts_of_the_books_it_reads(books, fake_claude):
    book = books[0]
    index = with_facts(books, book["title"], ACME)
    fake_claude.responses.append(text_message(leaky_answer(book["chapters"][0]["id"], "Built it.")))
    found = await run(fake_claude, books, index, "Quellwater")
    assert [e["type"] for e in found] == ["words", "decision", "pick", "heading", "done"]
    # The word match it shows at once finds them by their facts too.
    assert found[0]["book_ids"][:1] == [book["_id"]]
    said = fake_claude.requests[0]["messages"][0]["content"][1]["text"]
    assert "<facts " in said and "Quellwater Medical" in said and "Weatherhead" in said
    # Not in the cached prefix: the shelf's text is the same for every search.
    assert "Quellwater" not in fake_claude.requests[0]["messages"][0]["content"][0]["text"]


async def test_a_line_that_would_show_a_fact_is_dropped(books, fake_claude):
    book = books[0]
    index = with_facts(books, book["title"], ACME)
    chapter_id = book["chapters"][0]["id"]
    # The member asked for medtech; the pick's line names the company they never wrote. The book stays, and its line
    # says only that it matches.
    fake_claude.responses.append(text_message(leaky_answer(chapter_id, "Sold Quellwater Medical.")))
    found = await run(fake_claude, books, index, "medtech")
    pick = next(e for e in found if e["type"] == "pick")
    assert pick["book_id"] == book["_id"] and pick["why"] == ask.FOUND_BY_FACTS
    assert "Quellwater" not in json.dumps(found)
    fake_claude.responses.append(
        text_message(leaky_answer(chapter_id, "Built it.", heading="A Weatherhead alum from 2009."))
    )
    found = await run(fake_claude, books, index, "medtech founder")
    assert [e["type"] for e in found] == ["words", "decision", "pick", "done"]


async def test_a_line_may_say_what_the_member_wrote(books, fake_claude):
    book = books[0]
    index = with_facts(books, book["title"], ACME)
    fake_claude.responses.append(
        text_message(
            leaky_answer(book["chapters"][0]["id"], "Worked at Quellwater.", heading="Quellwater, yes.")
        )
    )
    found = await run(fake_claude, books, index, "anyone from quellwater")
    assert [e["type"] for e in found] == ["words", "decision", "pick", "heading", "done"]


def test_words_the_shelf_writes_are_no_secret(books):
    book = books[0]
    index = with_facts(books, book["title"], {"organizations": ["Quellwater Medical"], "city": "Cleveland"})
    private = index.private_words(book["_id"])
    assert "quellwater" in private
    written = {w for w in ("medical", "cleveland") if w in index.public_words}
    assert written and not written & private


# From the seed file.

SEEDED = {
    **copy.deepcopy(PERSON),
    "ask_me_about": ["Running a small press", "Letterpress repair"],
    "about_line": "Editor of an invented press.",
    "cwru": {"school": "College of Arts and Sciences", "degree": "BA", "year": 2011},
    "facts": {
        "organizations": ["Lantern Hill Press"],
        "fields": ["publishing"],
        "city": "Akron",
        "stage": "funded",
    },
}


async def test_seeding_keeps_the_facts_apart_from_the_book(database, tmp_path):
    await seed_people(database, tmp_path, SEEDED)
    book_id = unclaimed.book_id_of(PERSON["key"])
    book = await database.books.find_one({"_id": book_id})
    assert book["ask_me_about"] == ["Running a small press", "Letterpress repair"]
    assert "facts" not in book and "cwru" not in book
    assert "Lantern" not in json.dumps(book, default=str)
    stored = await database.search_facts.find_one({"_id": book_id})
    assert stored["author_id"] == f"unclaimed-{book_id}" and list(stored["by"]) == ["seed"]
    seeded = stored["by"]["seed"]
    assert seeded["schools"] == [{"school": "College of Arts and Sciences", "degree": "BA", "year": 2011}]
    assert seeded["organizations"] == ["Lantern Hill Press"] and seeded["stage"] == "funded"
    # Removed with the book.
    await unclaimed.remove_seeded(database, [PERSON["key"]])
    assert await database.search_facts.count_documents({}) == 0


async def test_a_seeded_person_is_found_by_company_and_year_but_never_shown_it(
    client, database, tmp_path, fake_claude
):
    await database.books.insert_many(sample_documents(datetime.now(UTC)))
    await seed_people(database, tmp_path, SEEDED)
    book_id = unclaimed.book_id_of(PERSON["key"])
    _, headers = await sign_in(client)
    for query in ("Lantern Hill", "class of 2011", "letterpress", "akron"):
        response = await client.get("/discovery/words", params={"q": f"{query} "}, headers=headers)
        assert response.json()["book_ids"][:1] == [book_id], query
    shown = (await client.get(f"/books/{book_id}", headers=headers)).text
    assert "Lantern" not in shown and "2011" not in shown and "Akron" not in shown


def test_a_bad_stage_is_refused(tmp_path):
    from tests.test_unclaimed_books import folder_of

    person = {**copy.deepcopy(SEEDED), "facts": {"stage": "unicorn"}}
    problems = unclaimed.load_folder(folder_of(tmp_path, person)).problems
    assert any("facts.stage" in problem for problem in problems), problems


async def test_each_source_keeps_its_own_part(database):
    await facts.save(database, "b1", "m1", facts.Facts(organizations=["Acme"], city="Akron"), source="resume")
    declared = facts.Facts(city="Cleveland", schools=[{"year": 2012}])
    await facts.save(database, "b1", "m1", declared, source="declared")
    found = (await facts.load(database, ["b1"]))["b1"]
    # What they declared wins a single value; lists join.
    assert found == {"organizations": ["Acme"], "city": "Cleveland", "schools": [{"year": 2012}]}
    # The résumé read again replaces only its part.
    await facts.save(database, "b1", "m1", facts.Facts(organizations=["Globex"]), source="resume")
    assert (await facts.load(database, ["b1"]))["b1"]["organizations"] == ["Globex"]
    await facts.save(database, "b1", "m1", facts.Facts(), source="resume")
    await facts.save(database, "b1", "m1", facts.Facts(), source="declared")
    assert await database.search_facts.count_documents({}) == 0


async def test_a_members_own_answers_outrank_their_resume(database):
    await facts.save(database, "b1", "m1", facts.Facts(organizations=["Acme"], city="Akron"), source="resume")
    await facts.save(
        database, "b1", "m1", facts.Facts(organizations=["Globex"], city="Toledo"), source="interview"
    )
    found = (await facts.load(database, ["b1"]))["b1"]
    assert found["city"] == "Toledo" and sorted(found["organizations"]) == ["Acme", "Globex"]
    await facts.save(database, "b1", "m1", facts.Facts(city="Cleveland"), source="declared")
    assert (await facts.load(database, ["b1"]))["b1"]["city"] == "Cleveland"


def test_a_word_from_the_same_group_as_the_need_shows_nothing_new(books):
    book = books[0]
    shelf = ask._Shelf(
        books, with_facts(books, book["title"], ACME), said="someone who sold a medtech company"
    )
    # They typed "sold": "exit" and "acquired" tell them nothing more.
    assert not shelf.leaks("Took the company to an exit.", [book["_id"]])
    assert shelf.leaks("Sold Quellwater.", [book["_id"]])


def test_a_word_the_shelf_writes_in_another_form_is_no_secret(books):
    book = books[0]
    index = with_facts(
        books, book["title"], {"schools": [{"school": "College of Arts and Sciences", "year": 2015}]}
    )
    assert "science" in index.public_words
    assert instant.stem("sciences") not in index.private_words(book["_id"])


def test_the_books_whose_facts_match_the_need_say_so_and_come_first(books):
    index = instant.Index(
        books,
        facts={
            books[0]["_id"]: facts.words({"schools": [{"year": 2004}]}),
            books[1]["_id"]: facts.words(ACME),
        },
        described={
            books[0]["_id"]: facts.described({"schools": [{"year": 2004}]}),
            books[1]["_id"]: facts.described(ACME),
        },
    )
    lines = [json.loads(line) for line in ask.facts_text(books, index, "class of 2009").split("\n")[1:-1]]
    assert lines[0] == {"book_id": books[1]["_id"], "facts": facts.described(ACME), "matches_need": True}
    # "Class" is every alumnus's: it marks nobody.
    assert "matches_need" not in lines[1]
    assert facts.described(ACME).startswith("CWRU class of 2009 (MBA, Weatherhead School of Management)")


async def test_a_member_declares_a_program_and_a_year(books, database):
    declared = facts.Facts(schools=[{"program": "BS Biomedical Engineering", "year": 2019}], city="Columbus")
    await facts.save(database, books[2]["_id"], "m1", declared, source="declared")
    found = (await facts.load(database, [books[2]["_id"]]))[books[2]["_id"]]
    assert facts.described(found) == "CWRU class of 2019 (BS Biomedical Engineering); city: Columbus"
    index = with_facts(books, books[2]["title"], found)
    assert first(index, "biomedical engineering 2019") == books[2]["title"]
