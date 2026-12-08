"""Open browsing (docs/design/system.md, "Open browsing", approved 2026-12-06): visitors read the shelf and
books without an account; checking out needs no book of your own; the reader card and "Help me write it"."""

import json
from datetime import UTC, datetime, timedelta

import pytest

from tests.fakes import text_message
from tests.test_checkouts import book, check_out, member
from trove.ai.client import get_claude
from trove.ai.scripted import ScriptedClaude
from trove.auth import service as auth_service
from trove.discovery.service import librarians_pick, week_of
from trove.main import app

CONTACT = {"linkedin_url": "https://www.linkedin.com/in/maya-lee", "phone": "216 555 0134"}


async def shelf_with_maya(client, database) -> tuple[str, dict]:
    """Maya with a book on the shelf and contact details saved, then signed out."""
    maya_id, maya = await member(client, database, "Maya")
    await client.put("/auth/me/contact", json=CONTACT, headers=maya)
    client.cookies.clear()
    return maya_id, maya


# Public reading


async def test_a_visitor_reads_the_shelf_and_a_book(client, database):
    await shelf_with_maya(client, database)
    shelf = await client.get("/books")
    assert shelf.status_code == 200
    assert [card["title"] for card in shelf.json()["books"]] == ["Maya's book"]

    opened = await client.get("/books/book-of-maya")
    assert opened.status_code == 200
    body = opened.json()
    assert body["author_name"] == "Maya Lee"
    assert body["chapters"][0]["text"] == "About it."


async def test_a_visitor_sees_the_name_and_nothing_else_about_the_author(client, database):
    maya_id, _ = await shelf_with_maya(client, database)
    text = (await client.get("/books/book-of-maya")).text + (await client.get("/books")).text
    for private in ("maya@example.com", "linkedin", "555 0134", maya_id, "quotes", "My words.", "copies"):
        assert private not in text, private


async def test_visitors_are_rate_limited_by_address(client, database, monkeypatch):
    await shelf_with_maya(client, database)
    monkeypatch.setattr(auth_service, "VISITOR_LIMIT", 3)
    for _ in range(3):
        assert (await client.get("/books")).status_code == 200
    # The book page shares the limit with the shelf.
    limited = await client.get("/books/book-of-maya")
    assert limited.status_code == 429
    assert "Retry-After" in limited.headers


async def test_members_are_not_rate_limited_as_visitors(client, database, monkeypatch):
    _, maya = await member(client, database, "Maya")
    monkeypatch.setattr(auth_service, "VISITOR_LIMIT", 1)
    for _ in range(3):
        assert (await client.get("/books", headers=maya)).status_code == 200


async def test_a_stale_session_reads_as_a_visitor(client, database):
    await shelf_with_maya(client, database)
    stale = {"Authorization": "Bearer not-a-session"}
    assert (await client.get("/books", headers=stale)).status_code == 200
    assert (await client.get("/books/book-of-maya", headers=stale)).status_code == 200


async def test_search_writes_and_your_own_book_still_need_sign_in(client, database):
    await shelf_with_maya(client, database)
    assert (await client.get("/discovery/search", params={"q": "book"})).status_code == 401
    assert (await client.get("/discovery/recommendation")).status_code == 401
    assert (await client.get("/books/me")).status_code == 401
    assert (await client.get("/books/me/state")).status_code == 401
    assert (
        await client.post("/checkouts", json={"book_id": "book-of-maya", "card": "Hi"})
    ).status_code == 401
    assert (
        await client.post("/checkouts/card/question", json={"book_id": "book-of-maya"})
    ).status_code == 401
    draft = {"book_id": "book-of-maya", "answer": "I study physics."}
    assert (await client.post("/checkouts/card/draft", json=draft)).status_code == 401


async def test_the_pick_is_a_shelf_book_with_a_quote_from_its_own_chapters(client, database):
    await database.books.insert_one(
        book(
            "quoted",
            "author-q",
            author_name="Rosa Diaz",
            chapters=[
                {
                    "id": "c1",
                    "title": "Labs",
                    "text": "Short. Pick the lab for the people, not the project.",
                    "quotes": [],
                }
            ],
        )
    )
    response = await client.get("/discovery/pick")
    assert response.status_code == 200
    pick = response.json()
    assert pick["book"]["id"] == "quoted"
    assert pick["book"]["author_name"] == "Rosa Diaz"
    assert pick["quote"] == "Pick the lab for the people, not the project."
    assert pick["chapter_title"] == "Labs"


async def test_the_pick_is_the_same_book_and_quote_all_week_for_everyone_without_a_book(client, database):
    for number in range(6):
        await database.books.insert_one(book(f"b{number}", f"author-{number}"))
    seen = [(await client.get("/discovery/pick")).json() for _ in range(10)]
    _, sam = await member(client, database, "Sam", with_book=False)
    seen.append((await client.get("/discovery/pick", headers=sam)).json())
    assert all(pick == seen[0] for pick in seen)
    assert seen[0]["book"] is not None and seen[0]["quote"]


async def test_a_new_week_chooses_again(database):
    for number in range(8):
        await database.books.insert_one(book(f"b{number}", f"author-{number}"))
    monday = datetime(2026, 12, 7, 9, tzinfo=UTC)
    weeks = {
        week_of(monday + timedelta(weeks=offset)): await librarians_pick(
            database, monday + timedelta(weeks=offset)
        )
        for offset in range(6)
    }
    assert len(weeks) == 6
    assert await database.weekly_picks.count_documents({}) == 6
    # Later in the same week, the same pick.
    assert await librarians_pick(database, monday + timedelta(days=6, hours=14)) == weeks["2026-W50"]


async def test_a_pick_that_leaves_the_shelf_is_chosen_again_that_week(database):
    await database.books.insert_one(book("first", "author-1"))
    now = datetime(2026, 12, 8, tzinfo=UTC)
    assert (await librarians_pick(database, now)).book.id == "first"
    await database.books.insert_one(book("second", "author-2"))
    await database.books.update_one({"_id": "first"}, {"$set": {"status": "off_shelf"}})
    assert (await librarians_pick(database, now)).book.id == "second"
    assert (await database.weekly_picks.find_one({"_id": week_of(now)}))["book_id"] == "second"


async def test_a_quote_the_author_edited_away_is_chosen_again(database):
    await database.books.insert_one(
        book("only", "author-o", chapters=[{"id": "c1", "title": "Labs", "text": QUOTE_A, "quotes": []}])
    )
    now = datetime(2026, 12, 8, tzinfo=UTC)
    assert (await librarians_pick(database, now)).quote == QUOTE_A
    await database.books.update_one({"_id": "only"}, {"$set": {"chapters.0.text": QUOTE_B}})
    assert (await librarians_pick(database, now)).quote == QUOTE_B


async def test_the_week_s_pick_never_goes_to_its_own_author(client, database):
    """A shelved member whose recommendation can't be made falls back to the general pick (QC 2026-12-07). When the
    week's pick is their own book, they get the week's runner-up instead, and the same one all week."""
    _, maya = await member(client, database, "Maya")
    for number in range(4):
        await database.books.insert_one(book(f"b{number}", f"author-{number}"))
    week = week_of(datetime.now(UTC))
    await database.weekly_picks.insert_one(
        {
            "_id": week,
            "book_id": "book-of-maya",
            "quote": "About it.",
            "chapter_title": "One thing",
            "chosen_at": datetime.now(UTC),
            "expires_at": datetime.now(UTC) + timedelta(days=14),
        }
    )
    client.cookies.clear()
    assert (await client.get("/discovery/pick")).json()["book"]["id"] == "book-of-maya"

    seen = [(await client.get("/discovery/pick", headers=maya)).json() for _ in range(5)]
    assert seen[0]["book"]["id"] not in (None, "book-of-maya")
    assert all(pick == seen[0] for pick in seen)
    runner_up = await database.weekly_picks.find_one({"_id": f"{week}-runner-up"})
    assert runner_up["book_id"] == seen[0]["book"]["id"]
    # Everyone else still gets the week's pick.
    client.cookies.clear()
    assert (await client.get("/discovery/pick")).json()["book"]["id"] == "book-of-maya"


async def test_an_author_whose_book_is_the_only_one_gets_no_pick(database):
    await database.books.insert_one(book("mine", "author-m"))
    now = datetime(2026, 12, 8, tzinfo=UTC)
    assert (await librarians_pick(database, now)).book.id == "mine"
    assert (await librarians_pick(database, now, reader_id="author-m")).book is None


QUOTE_A = "Pick the lab for the people you will work beside, not the project."
QUOTE_B = "Ask the graduate students what a hard week in that lab looks like."


async def test_the_pick_never_shows_a_book_off_the_shelf_or_with_no_copies_left(client, database):
    await database.books.insert_one(book("gone", "author-g", status="off_shelf"))
    await database.books.insert_one(book("lent", "author-l", copies=1))
    _, sam = await member(client, database, "Sam", with_book=False)
    assert (await check_out(client, sam, "lent")).status_code == 201
    client.cookies.clear()
    assert (await client.get("/discovery/pick")).json() == {
        "book": None,
        "quote": None,
        "chapter_title": None,
    }


async def test_the_pick_is_rate_limited_with_the_other_public_reads(client, database, monkeypatch):
    monkeypatch.setattr(auth_service, "VISITOR_LIMIT", 2)
    assert (await client.get("/books")).status_code == 200
    assert (await client.get("/discovery/pick")).status_code == 200
    assert (await client.get("/discovery/pick")).status_code == 429


# The member's book state


async def test_the_book_state_follows_the_member(client, database):
    sam_id, sam = await member(client, database, "Sam", with_book=False)

    async def state() -> str:
        return (await client.get("/books/me/state", headers=sam)).json()["state"]

    assert await state() == "none"
    await database.interviews.insert_one({"_id": "i1", "user_id": sam_id, "stage": "interviewing"})
    assert await state() == "in_progress"
    # Past the questions there is still no book record until a title is chosen: the reveal waits (QA 12-07, area 3).
    for stage in ("drafting", "choosing", "finishing"):
        await database.interviews.update_one({"_id": "i1"}, {"$set": {"stage": stage}})
        assert await state() == "at_reveal", stage
    await database.interviews.update_one({"_id": "i1"}, {"$set": {"stage": "reviewing"}})
    await database.books.insert_one(book("sams", sam_id, status="draft", published_at=None))
    assert await state() == "drafted"
    await database.books.update_one({"_id": "sams"}, {"$set": {"status": "on_shelf"}})
    assert await state() == "shelved"
    await database.books.update_one({"_id": "sams"}, {"$set": {"status": "off_shelf"}})
    assert await state() == "taken_down"


# Checking out without a book


async def test_three_open_checkouts_without_a_book(client, database):
    for name in ("Maya", "Ana", "Bo", "Cy"):
        await member(client, database, name)
    _, sam = await member(client, database, "Sam", with_book=False)
    for name in ("maya", "ana", "bo"):
        assert (await check_out(client, sam, f"book-of-{name}")).status_code == 201
    refused = await check_out(client, sam, "book-of-cy")
    assert refused.status_code == 409
    assert refused.json()["detail"] == "You have three checkouts open."


# "Help me write it"


async def test_the_question_names_the_author(client, database):
    await member(client, database, "Maya")
    _, sam = await member(client, database, "Sam", with_book=False)
    response = await client.post("/checkouts/card/question", json={"book_id": "book-of-maya"}, headers=sam)
    assert response.status_code == 200
    assert response.json() == {
        "question": "What are you studying, and what made you pick Maya's book?",
        "author_first_name": "Maya",
    }


async def test_a_sample_book_s_author_still_gets_a_first_name(client, database):
    await database.books.insert_one(book("sample", "no-account", author_name="Rosa Diaz"))
    _, sam = await member(client, database, "Sam", with_book=False)
    response = await client.post("/checkouts/card/question", json={"book_id": "sample"}, headers=sam)
    assert response.json()["author_first_name"] == "Rosa"


async def test_no_card_for_your_own_book_or_one_off_the_shelf(client, database):
    _, maya = await member(client, database, "Maya")
    await database.books.insert_one(book("gone", "someone", status="off_shelf"))
    mine = await client.post("/checkouts/card/question", json={"book_id": "book-of-maya"}, headers=maya)
    assert mine.status_code == 409
    gone = await client.post("/checkouts/card/question", json={"book_id": "gone"}, headers=maya)
    assert gone.status_code == 404


async def test_the_draft_comes_only_from_the_answer(client, database, fake_claude):
    await member(client, database, "Maya")
    _, sam = await member(client, database, "Sam", with_book=False)
    fake_claude.responses.append(
        text_message('{"card": "I study chemistry and want to know how you chose a lab."}')
    )
    answer = "chemistry, second year. I want to know how she chose a lab"
    response = await client.post(
        "/checkouts/card/draft", json={"book_id": "book-of-maya", "answer": answer}, headers=sam
    )
    assert response.status_code == 200
    assert response.json() == {"card": "I study chemistry and want to know how you chose a lab."}

    [request] = fake_claude.requests
    assert "Grounding" in request["system"] and "résumé" in request["system"]
    sent = json.loads(request["messages"][-1]["content"])
    assert sent == {
        "author_first_name": "Maya",
        "book_title": "Maya's book",
        "question": "What are you studying, and what made you pick Maya's book?",
        "answer": answer,
    }
    # Nothing about the reader beyond their answer goes to Claude: no name, email or book of theirs.
    assert "Sam" not in request["messages"][-1]["content"]
    # Nothing is saved: the reader sends the card themselves.
    assert await database.checkouts.count_documents({}) == 0


async def test_an_empty_draft_asks_for_more(client, database, fake_claude):
    await member(client, database, "Maya")
    _, sam = await member(client, database, "Sam", with_book=False)
    fake_claude.responses.append(text_message('{"card": ""}'))
    response = await client.post(
        "/checkouts/card/draft", json={"book_id": "book-of-maya", "answer": "idk"}, headers=sam
    )
    assert response.status_code == 422
    assert "a little more" in response.json()["detail"]


@pytest.mark.parametrize(
    "reply",
    [
        text_message("not json"),
        text_message('{"card": "' + "x" * 1001 + '"}'),
        text_message("", stop_reason="refusal"),
    ],
)
async def test_a_failed_draft_leaves_the_card_to_the_reader(client, database, fake_claude, reply):
    await member(client, database, "Maya")
    _, sam = await member(client, database, "Sam", with_book=False)
    fake_claude.responses.append(reply)
    response = await client.post(
        "/checkouts/card/draft", json={"book_id": "book-of-maya", "answer": "I study art."}, headers=sam
    )
    assert response.status_code == 502
    assert "write it yourself" in response.json()["detail"]


async def test_drafts_are_rate_limited(client, database, fake_claude):
    await member(client, database, "Maya")
    _, sam = await member(client, database, "Sam", with_book=False)
    fake_claude.responses.extend(text_message('{"card": "I study art."}') for _ in range(20))
    body = {"book_id": "book-of-maya", "answer": "I study art."}
    for _ in range(20):
        assert (await client.post("/checkouts/card/draft", json=body, headers=sam)).status_code == 200
    assert (await client.post("/checkouts/card/draft", json=body, headers=sam)).status_code == 429


async def test_the_scripted_ai_drafts_a_card(client, database):
    await member(client, database, "Maya")
    _, sam = await member(client, database, "Sam", with_book=False)
    app.dependency_overrides[get_claude] = lambda: ScriptedClaude()
    try:
        response = await client.post(
            "/checkouts/card/draft",
            json={"book_id": "book-of-maya", "answer": "  I study   design.  "},
            headers=sam,
        )
    finally:
        app.dependency_overrides.pop(get_claude, None)
    assert response.status_code == 200
    assert response.json() == {"card": "I study design."}


async def test_a_search_seeds_the_draft(client, database, fake_claude):
    await member(client, database, "Maya")
    _, sam = await member(client, database, "Sam", with_book=False)
    fake_claude.responses.append(text_message('{"card": "I study biology and am choosing a research lab."}'))
    body = {
        "book_id": "book-of-maya",
        "answer": "Biology, junior year.",
        "seed": "how to choose a research lab",
    }
    response = await client.post("/checkouts/card/draft", json=body, headers=sam)
    assert response.status_code == 200
    [request] = fake_claude.requests
    sent_to_claude = json.loads(request["messages"][-1]["content"])
    assert sent_to_claude["answer"] == "Biology, junior year."
    assert sent_to_claude["search"] == "how to choose a research lab"
    assert "search" in request["system"]


async def test_without_a_search_the_draft_has_only_the_answer(client, database, fake_claude):
    await member(client, database, "Maya")
    _, sam = await member(client, database, "Sam", with_book=False)
    fake_claude.responses.append(text_message('{"card": "I study biology."}'))
    body = {"book_id": "book-of-maya", "answer": "Biology."}
    assert (await client.post("/checkouts/card/draft", json=body, headers=sam)).status_code == 200
    sent_to_claude = json.loads(fake_claude.requests[0]["messages"][-1]["content"])
    assert "search" not in sent_to_claude


async def test_a_seed_is_short(client, database, fake_claude):
    await member(client, database, "Maya")
    _, sam = await member(client, database, "Sam", with_book=False)
    body = {"book_id": "book-of-maya", "answer": "Biology.", "seed": "x" * 301}
    assert (await client.post("/checkouts/card/draft", json=body, headers=sam)).status_code == 422
    assert fake_claude.requests == []


@pytest.mark.parametrize(
    "fragment",
    [
        "Both matter, in that order, and I learned it the hard way.",
        "That was the moment I knew the lab was the wrong one for me.",
        "It took me two years to see why the advisor mattered most.",
        "The next thing I did was ask every grad student over coffee.",
        "They told me to pick the people and not the project at all.",
        "Short and plain.",
    ],
)
def test_the_pick_never_quotes_a_fragment(fragment):
    from trove.discovery.service import book_quote

    standalone = "Choosing a lab is really choosing the people you will learn from every day."
    chapters = [{"id": "c1", "title": "Labs", "text": f"{fragment} {standalone}"}]
    for _ in range(20):
        assert book_quote({"chapters": chapters}) == (standalone, "Labs")


def test_with_no_sentence_standing_alone_the_pick_quotes_the_opening_words():
    from trove.discovery.service import book_quote

    text = "Both matter, in that order. It was hard."
    assert book_quote({"chapters": [{"id": "c1", "title": "Labs", "text": text}]}) == (text, "Labs")


def test_the_pick_prefers_a_full_thought():
    from trove.discovery.service import book_quote

    full = "Choosing a lab is really choosing the people you will learn from every day."
    text = f"Ask the students in the lab, not just the advisor. {full}"
    for _ in range(20):
        assert book_quote({"chapters": [{"id": "c1", "title": "Labs", "text": text}]}) == (full, "Labs")


def test_a_classroom_behind_one_address_stays_under_the_visitor_limit():
    assert auth_service.VISITOR_LIMIT == 1200 and auth_service.VISITOR_SECONDS == 300
