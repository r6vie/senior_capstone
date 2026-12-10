"""A book's contents lines and Ask me about topics (books/lines.py), the caps the new book page set, and the backfill
for books written before it (docs/design/system.md, "Build handoff: the book"; Josef 2026-12-09)."""

import json

import pytest

from tests.fakes import FakeClaude, text_message
from tests.test_book_editing import edit, edit_chapter, my_book
from tests.test_growing_books import member, shelve_book
from trove import backfill_book_lines as backfill
from trove.books import lines
from trove.talks import refit


def fit_reply(lines_: list[tuple[int, str]] = (), topics: list[str] = (), **parts) -> object:
    return text_message(
        json.dumps(
            {"lines": [{"chapter": n, "line": line} for n, line in lines_], "topics": list(topics), **parts}
        )
    )


def book(**fields) -> dict:
    return {
        "_id": "b1",
        "title": "Thick without gums",
        "blurb": "I make sauces thick without gums. I learned it in a hospital kitchen. It took me 3 years.",
        "chapters": [
            {"id": "c1", "title": "Starch, slowly", "text": "I cook the starch for an hour."},
            {"id": "c2", "title": "The hospital kitchen", "text": "Patients couldn't swallow thin soup."},
        ],
        **fields,
    }


@pytest.fixture
async def author(client, database, fake_claude):
    person = await member(client, "lines@case.edu")
    person["book"] = await shelve_book(database, person["id"])
    return person


# What the model writes is checked in code before anything is kept.


async def test_only_lines_and_topics_that_pass_the_checks_are_kept():
    claude = FakeClaude(
        fits=[
            fit_reply(
                [(1, "Why an hour of slow heat beats any gum"), (2, "x" * 91), (3, "Not a chapter")],
                [
                    "Thickening without gums",
                    "Thickening without gums",
                    "y" * 41,
                    "Hospital food",
                    "Call me at a@b.co",
                ],
            )
        ]
    )
    found = await lines.fit(claude, book(), lines=["c1", "c2"], topics=True)
    assert found.lines == {"c1": "Why an hour of slow heat beats any gum"}
    assert found.topics == ["Thickening without gums", "Hospital food"]
    assert "lines for chapters 1, 2; topics" in claude.fit_requests[0]["messages"][-1]["content"]


def test_a_line_is_not_its_title_nor_about_the_chapter_nor_a_new_number():
    chapter = book()["chapters"][0]
    assert lines.usable_line("Starch, slowly", chapter) is None
    assert lines.usable_line("In this chapter, starch", chapter) is None
    assert lines.usable_line("Cooking starch for 2 hours", chapter) is None
    assert lines.usable_line("  Cooking   starch for an hour ", chapter) == "Cooking starch for an hour"


def test_a_shorter_summary_may_only_cut_the_old_one():
    old = book()
    assert lines.usable_summary("I make sauces thick without gums. It took me 3 years.", old)
    assert lines.usable_summary("I make sauces thick without gums. It took me 4 years.", old) is None
    assert lines.usable_summary("I make award-winning sauces.", old) is None
    long = "I make sauces thick without gums. " + "I learned it in a hospital kitchen. " * 9
    assert (
        lines.usable_summary(long, old).endswith("kitchen.") and len(lines.usable_summary(long, old)) <= 300
    )
    assert lines.usable_title("Thick without", old) == "Thick without"
    assert lines.usable_title("Thick and creamy", old) is None


async def test_nothing_asked_calls_nothing():
    claude = FakeClaude()
    assert (await lines.fit(claude, book(), lines=[])).lines == {}
    assert claude.fit_requests == []


# Saving: lines only onto the text they came from, topics only where there were none.


async def test_a_line_waits_if_its_chapter_changed_meanwhile(database):
    await database.books.insert_one(book())
    stale = book()
    stale["chapters"][0]["text"] = "What the chapter said before."
    await lines.save_lines(database, stale, {"c1": "Old line", "c2": "Swallowing is the whole problem"})
    saved = (await database.books.find_one({"_id": "b1"}))["chapters"]
    assert [c.get("contents_line") for c in saved] == [None, "Swallowing is the whole problem"]


async def test_refresh_fills_missing_topics_but_keeps_a_cleared_list(database):
    await database.books.insert_one(book())
    claude = FakeClaude(fits=[fit_reply([(1, "Slow heat"), (2, "Swallowing")], ["Hospital food"])])
    await lines.refresh(database, claude, "b1")
    saved = await database.books.find_one({"_id": "b1"})
    assert saved["ask_me_about"] == ["Hospital food"]
    assert [c["contents_line"] for c in saved["chapters"]] == ["Slow heat", "Swallowing"]
    # Everything there: nothing to ask.
    await lines.refresh(database, claude, "b1")
    assert len(claude.fit_requests) == 1
    await database.books.update_one({"_id": "b1"}, {"$set": {"ask_me_about": []}})
    await lines.refresh(database, FakeClaude(fits=[fit_reply(topics=["New"])]), "b1")
    assert (await database.books.find_one({"_id": "b1"}))["ask_me_about"] == []


async def test_refresh_never_raises(database):
    await database.books.insert_one(book())
    await lines.refresh(database, FakeClaude(fits=[text_message("not json")]), "b1")
    await lines.refresh(database, None, "b1")
    await lines.refresh(database, FakeClaude(), "missing")


# The member's own book.


async def test_a_member_edits_their_topics(client, database, author):
    response = await edit(
        client, author, ask_me_about=["  Selling to  hospitals ", "Leaving a PhD", "Leaving a PhD"]
    )
    assert response.status_code == 200, response.text
    assert response.json()["ask_me_about"] == ["Selling to hospitals", "Leaving a PhD"]
    opened = (await client.get(f"/books/{author['book']['_id']}")).json()
    assert opened["ask_me_about"] == ["Selling to hospitals", "Leaving a PhD"]
    assert (await edit(client, author, ask_me_about=[])).json()["ask_me_about"] == []
    for refused in (["a", "b", "c", "d", "e"], ["x" * 41], ["write me at me@example.com"], [""]):
        assert (await edit(client, author, ask_me_about=refused)).status_code == 422, refused


async def test_the_caps_are_lower_now(client, author):
    assert (await edit(client, author, title="t" * 61)).status_code == 422
    assert (await edit(client, author, blurb="b" * 301)).status_code == 422
    assert (await edit(client, author, blurb="b" * 300)).status_code == 200
    chapter = (await my_book(client, author))["chapters"][0]["id"]
    assert (await edit_chapter(client, author, chapter, title="t" * 61)).status_code == 422


async def test_a_new_chapter_text_gets_a_new_line(client, database, author, fake_claude):
    fake_claude.fits = [fit_reply([(1, "What the new words are about")])]
    chapter = (await my_book(client, author))["chapters"][0]["id"]
    await edit_chapter(client, author, chapter, title="Only the title")
    assert fake_claude.fit_requests == []
    response = await edit_chapter(client, author, chapter, text="My own new words about it.")
    assert response.status_code == 200
    assert "Set: lines for chapters 1;" in fake_claude.fit_requests[0]["messages"][-1]["content"]
    assert (await my_book(client, author))["chapters"][0]["contents_line"] == "What the new words are about"


# The backfill and the seed-file refit.


def test_what_a_book_needs():
    member_book = book(blurb="b" * 301, title="t" * 61)
    member_book["chapters"][1]["contents_line"] = "Has one"
    needs = backfill.needs_of(member_book)
    # A member's own long summary and title are shortened too (Josef, 2026-12-09: "Yes, AI shortens").
    assert (needs.lines, needs.topics, needs.summary, needs.title) == (["c1"], True, True, True)
    unclaimed = book(unclaimed=True, blurb="b" * 301, ask_me_about=["a" * 25])
    needs = backfill.needs_of(unclaimed)
    assert (needs.topics, needs.summary, needs.title, needs.trim) == (True, True, False, False)
    # Four short topics: the first three are kept, with no AI.
    needs = backfill.needs_of(book(ask_me_about=["a", "b", "c", "d"], chapters=[]))
    assert (needs.topics, needs.trim) == (False, True)
    assert not backfill.needs_of(book(ask_me_about=[], chapters=[])).any()


async def test_the_backfill_keeps_a_members_edit_made_meanwhile(database):
    await database.books.insert_one(book(unclaimed=True, ask_me_about=["a" * 25]))
    read = await database.books.find_one({"_id": "b1"})
    await database.books.update_one({"_id": "b1"}, {"$set": {"title": "Edited meanwhile"}})
    claude = FakeClaude(
        fits=[
            fit_reply(
                [(1, "Slow heat"), (2, "Swallowing")], ["Sauces"], summary="I make sauces thick without gums."
            )
        ]
    )
    await backfill.backfill(database, claude, read, backfill.needs_of(read))
    saved = await database.books.find_one({"_id": "b1"})
    assert saved["ask_me_about"] == ["Sauces"] and saved["blurb"] == read["blurb"]
    assert [c["contents_line"] for c in saved["chapters"]] == ["Slow heat", "Swallowing"]


async def test_a_seed_file_is_fitted_from_its_own_words():
    person = {
        "title": "Thick without gums",
        "blurb": book()["blurb"] + " " + "More of my words here. " * 10,
        "ask_me_about": ["One", "Two", "Three", "Four", "Five"],
        "chapters": [{"title": c["title"], "text": c["text"], "quotes": ["q"]} for c in book()["chapters"]],
        "source": {
            "written_from": [
                {"publication": "Case Alumnus", "url": "https://x.org/a", "year": 2024, "kind": "Q&A"}
            ]
        },
    }
    needs = refit.needs_of(person)
    assert (needs.lines, needs.topics, needs.summary) == (["0", "1"], True, True)
    claude = FakeClaude(
        fits=[
            fit_reply(
                [(1, "Slow heat"), (2, "Swallowing")],
                ["One", "Two"],
                summary="I make sauces thick without gums.",
            )
        ]
    )
    fitted, _cost = await refit.refit(claude, person, needs)
    assert [c["contents_line"] for c in fitted["chapters"]] == ["Slow heat", "Swallowing"]
    assert fitted["ask_me_about"] == ["One", "Two"] and fitted["blurb"] == "I make sauces thick without gums."
    assert fitted["sources"] == [
        {"name": "Case Alumnus", "url": "https://x.org/a", "year": 2024, "kind": "interview"}
    ]


async def test_the_dry_run_shows_each_shortening_before_and_after(capsys):
    long = book(blurb=book()["blurb"] + " More words of mine here." * 10, title="Thick without gums " * 4)
    claude = FakeClaude(
        fits=[fit_reply(summary="I make sauces thick without gums.", title="Thick without gums")]
    )
    spent = await backfill.preview(claude, [(long, backfill.needs_of(long))])
    shown = capsys.readouterr().out
    assert "Title, after (18): Thick without gums" in shown
    assert "Summary, after (33): I make sauces thick without gums." in shown
    assert f"Summary, before ({len(long['blurb'])})" in shown and spent >= 0
