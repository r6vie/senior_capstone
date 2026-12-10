"""Chapters as core experiences (Josef, 2026-12-09): old books get titles that name the experience, with the scene
moved to the contents line (books/retitle.py and the backfill's --retitle), and a title or summary the member wrote
is never replaced by the Librarian."""

import json
from types import SimpleNamespace

from tests.fakes import FakeClaude, text_message
from tests.test_book_editing import edit, edit_chapter, my_book
from tests.test_book_lines import author, book  # noqa: F401  (author is a fixture)
from trove import backfill_book_lines as backfill
from trove.books import retitle
from trove.books.service import revised_chapters


def retitle_reply(*chapters: tuple[int, str, str]) -> object:
    return text_message(
        json.dumps({"chapters": [{"chapter": n, "title": t, "line": line} for n, t, line in chapters]})
    )


async def test_only_titles_that_pass_the_checks_are_kept():
    old = book()
    old["chapters"].append({"id": "c3", "title": "Mine", "text": "I wrote this title.", "title_edited": True})
    old["chapters"].append({"id": "c4", "title": "Four", "text": "Nothing with numbers."})
    claude = FakeClaude(
        [
            retitle_reply(
                (1, "Thickening sauces in a hospital kitchen", "An hour of slow heat for the starch"),
                (2, "Thickening sauces in a hospital kitchen", "Patients who couldn't swallow thin soup"),
                (3, "Anything else", "Some line here"),
                (4, "10 years of cooking", "A line with no number"),
            )
        ]
    )
    found = await retitle.retitle(claude, old)
    assert claude.requests[0]["model"] == retitle.RETITLE_MODEL
    # The second takes the first's title, the member's own stays, and a number the chapter doesn't have goes.
    assert found.chapters == {
        "c1": ("Thickening sauces in a hospital kitchen", "An hour of slow heat for the starch")
    }
    assert retitle.usable_title("t" * 61, old["chapters"][0], []) is None
    assert retitle.usable_title("Thick without gums", old["chapters"][0], ["Thick without gums"]) is None


async def test_a_book_of_the_members_own_titles_costs_nothing():
    old = book()
    for chapter in old["chapters"]:
        chapter["title_edited"] = True
    claude = FakeClaude()
    assert (await retitle.retitle(claude, old)).chapters == {} and claude.requests == []


async def test_a_title_the_member_wrote_survives_a_revision(client, author):  # noqa: F811
    chapter = (await my_book(client, author))["chapters"][0]
    assert (await edit_chapter(client, author, chapter["id"], title="My own words")).status_code == 200
    stored = (await my_book(client, author))["chapters"][0]
    improved = {"id": chapter["id"], "title": "The Librarian's", "text": "New text.", "quotes": []}
    old = [stored | {"title_edited": True}]
    [kept] = revised_chapters(old, improved=[improved], added=[], removed=[])
    assert (kept["title"], kept["text"], kept["title_edited"]) == ("My own words", "New text.", True)
    # Without the flag, the approved title goes in.
    [taken] = revised_chapters([stored], improved=[improved], added=[], removed=[])
    assert taken["title"] == "The Librarian's"


async def test_a_summary_the_member_wrote_is_flagged(client, database, author):  # noqa: F811
    assert (await edit(client, author, blurb="I write my own summary.")).status_code == 200
    assert (await database.books.find_one({"_id": author["book"]["_id"]}))["blurb_edited"] is True


async def test_the_retitle_dry_run_saves_its_plan_and_write_saves_just_that(
    database, tmp_path, monkeypatch, capsys
):
    monkeypatch.chdir(tmp_path)
    await database.books.insert_one(book(author_id="u1"))
    await database.books.insert_one(book(_id="b2", unclaimed=True))
    books = [b async for b in database.books.find({})]
    settings = SimpleNamespace(mongodb_database="trove_test")
    claude = FakeClaude(
        [
            retitle_reply(
                (1, "Thickening sauces without gums", "An hour of slow heat"),
                (2, "Cooking for patients", "Thin soup they couldn't swallow"),
            )
        ]
    )
    monkeypatch.setattr(backfill, "get_claude", lambda: claude)
    assert await backfill.retitle_members(database, settings, books, write=False) == 0
    shown = capsys.readouterr().out
    assert "- Starch, slowly\n  -> Thickening sauces without gums\n     An hour of slow heat" in shown
    assert len(claude.requests) == 1  # the unclaimed book isn't a member's
    assert (await database.books.find_one({"_id": "b1"}))["chapters"][0]["title"] == "Starch, slowly"
    # The member renames the second chapter before --write: theirs stays.
    await database.books.update_one(
        {"_id": "b1"}, {"$set": {"chapters.1.title": "Mine now", "chapters.1.title_edited": True}}
    )
    books = [b async for b in database.books.find({})]
    assert await backfill.retitle_members(database, settings, books, write=True) == 0
    saved = (await database.books.find_one({"_id": "b1"}))["chapters"]
    assert [(c["title"], c.get("contents_line")) for c in saved] == [
        ("Thickening sauces without gums", "An hour of slow heat"),
        ("Mine now", None),
    ]
    assert len(claude.requests) == 1  # --write made no call


async def test_the_plate_shows_the_authors_cwru_line(client, database, author):  # noqa: F811
    path = f"/books/{author['book']['_id']}"
    assert (await client.get(path)).json()["author_cwru"] is None
    await database.users.update_one(
        {"_id": author["id"]}, {"$set": {"program": "Computer Science", "class_year": 2027}}
    )
    shown = {"line": "Computer Science · 2027", "verified": False}
    assert (await client.get(path)).json()["author_cwru"] == shown
    assert (await my_book(client, author))["author_cwru"] == shown
    await database.users.update_one({"_id": author["id"]}, {"$unset": {"program": ""}})
    assert (await client.get(path)).json()["author_cwru"]["line"] == "2027"


def test_the_question_count_moves_with_answers_not_skips():
    """Josef, 2026-12-09: two skips made the counter say 12 twice while the hard stop waited for one more answer."""
    from trove.interview.service import question_count

    def interview(answers: list[str]) -> dict:
        turns = [{"question": f"Q{n}", "answer": a, "phase": "dig"} for n, a in enumerate(answers, start=1)]
        return {"stage": "interviewing", "turns": turns, "current": {"question_id": "q", "question": "Next?"}}

    eleven_with_two_skips = ["", *["an answer"] * 3, "", *["an answer"] * 8]
    assert question_count(interview(eleven_with_two_skips)) == {"question_number": 12, "is_last": True}
    ten_with_two_skips = eleven_with_two_skips[:-1]
    assert question_count(interview(ten_with_two_skips)) == {"question_number": 11, "is_last": False}
    # Sixteen turns in all is a stop too: the last question says 12 however many were answered.
    many_skips = ["", "", "", "", "", "", *["an answer"] * 9]
    assert question_count(interview(many_skips)) == {"question_number": 12, "is_last": True}
    assert question_count({**interview([]), "stage": "adding"}) == {"question_number": None, "is_last": False}
