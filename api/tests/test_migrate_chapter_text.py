"""The one-off move from a chapter's summary and body to one text (trove/migrate_chapter_text.py)."""

from trove.books import migrations as books
from trove.interview import migrations as interview


def old(n: int, **extra) -> dict:
    return {"id": f"c{n}", "title": f"T{n}", "summary": f"Short {n}.", "quotes": ["q"], **extra}


async def test_books_get_one_text_from_the_body_or_the_summary(database):
    await database.books.insert_many(
        [
            {
                "_id": "old",
                "author_id": "a1",
                "chapters": [
                    old(0, body="Long 0.", body_edited=True),
                    old(1, body=None),
                    # Edited after the deploy, before the migration: the newest words win.
                    old(2, body="Long 2.", text="Mine now.", text_edited=True),
                ],
                "previous_version": {"chapters": [old(0)]},
            },
            {
                "_id": "new",
                "author_id": "a2",
                "chapters": [{"id": "c0", "title": "T", "text": "Already.", "quotes": ["q"]}],
            },
        ]
    )
    assert await books.chapter_text(database, dry_run=True) == 1
    assert (await database.books.find_one({"_id": "old"}))["chapters"][0]["summary"] == "Short 0."

    assert await books.chapter_text(database) == 1
    book = await database.books.find_one({"_id": "old"})
    assert book["chapters"] == [
        {"id": "c0", "title": "T0", "quotes": ["q"], "text": "Long 0.", "text_edited": True},
        {"id": "c1", "title": "T1", "quotes": ["q"], "text": "Short 1."},
        {"id": "c2", "title": "T2", "quotes": ["q"], "text": "Mine now.", "text_edited": True},
    ]
    assert book["previous_version"]["chapters"] == [
        {"id": "c0", "title": "T0", "quotes": ["q"], "text": "Short 0."}
    ]
    # Safe to run again.
    assert await books.chapter_text(database) == 0
    assert await database.books.find_one({"_id": "old"}) == book


async def test_interviews_get_one_text_everywhere_they_keep_chapters(database):
    change = {
        **old(1),
        "kind": "improve",
        "chapter_id": "c1",
        "note": "n",
        "current": {"title": "T1", "summary": "Was."},
    }
    await database.interviews.insert_one(
        {
            "_id": "i",
            "draft": {"pool": [old(0), old(1)], "titles": [], "blurb": "b"},
            "bodies": {"c0": "The body of c0."},
            "prepared": {"0": {"title": "A", "book": {"chapters": [old(1)], "blurb": "b"}}, "1": None},
            "proposal": {"changes": [change], "blurb": None},
            "removed_chapters": [{"id": "c9", "title": "Gone", "summary": "Was here."}],
            "declined_changes": [],
        }
    )
    assert await interview.chapter_text(database) == 1
    saved = await database.interviews.find_one({"_id": "i"})
    assert [c["text"] for c in saved["draft"]["pool"]] == ["The body of c0.", "Short 1."]
    assert saved["prepared"]["0"]["book"]["chapters"][0]["text"] == "Short 1."
    assert saved["proposal"]["changes"][0]["text"] == "Short 1."
    assert saved["proposal"]["changes"][0]["current"] == {"title": "T1", "text": "Was."}
    assert saved["removed_chapters"] == [{"id": "c9", "title": "Gone", "text": "Was here."}]
    assert "bodies" not in saved
    assert "summary" not in saved["draft"]["pool"][0]
    assert await interview.chapter_text(database) == 0
