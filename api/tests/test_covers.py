"""Book covers drawn for email (trove/books/covers.py): the web's art and lettering, on addresses that change with
the cover."""

import json
from io import BytesIO
from pathlib import Path

from PIL import Image

from trove.books import covers
from trove.books.service import cover_url

WEB = Path(__file__).resolve().parents[2] / "web" / "src" / "ui"


def test_a_book_has_the_same_art_in_email_as_on_every_screen():
    manifest = json.loads((WEB / "art/watercolor/manifest.json").read_text())
    assert [art["key"] for art in covers.arts()] == [art["key"] for art in manifest["arts"]]
    # The web's artFor (FNV-1a over the id), for ids checked in a browser.
    assert covers.art_for("b1", None)["key"] == manifest["arts"][28]["key"]
    assert covers.art_for("abc", None)["key"] == manifest["arts"][11]["key"]
    assert covers.art_for("b1", "watercolor/lake")["key"] == "lake"
    assert covers.art_for("b1", "watercolor/gone")["key"] == manifest["arts"][28]["key"]


def test_everything_a_cover_is_drawn_from_is_there():
    # The Dockerfile copies exactly these into the image.
    for art in covers.arts():
        assert (covers.ART / art["cover"].replace("covers/", "covers/shelf/")).is_file(), art["key"]
    for weight in (700, 800):
        assert (covers.FONTS / f"barlowcondensed-{weight}-latin.woff2").is_file()


def test_a_cover_is_the_shelf_book_at_2x():
    picture = Image.open(BytesIO(covers.cover_png("Check the Slats First", "Ingrid Solberg", "lake")))
    assert picture.size == (352, 514)
    assert picture.format == "PNG"
    # Its corners are clear and its outline is ink (near enough: the picture keeps 256 colours).
    rgba = picture.convert("RGBA")
    assert rgba.getpixel((0, 0))[3] == 0
    assert all(abs(channel - 17) <= 6 for channel in rgba.getpixel((176, 1))[:3])


def test_a_long_title_is_balanced_onto_its_lines():
    font = covers._font(800, 58)
    title = "A VERY LONG TITLE THAT NEEDS THREE LINES"
    lines = covers._balanced(title, font, 0.58, 282)
    greedy = covers._wrap(title, font, 0.58, 282)
    assert len(lines) == len(greedy)
    # Balanced: the same number of lines, set no wider than the greedy wrap's widest. (A spread between lines
    # depends on the font's exact advances, which differ a little between FreeType builds.)
    widest = max(covers._width(font, line, 0.58) for line in lines)
    assert widest <= max(covers._width(font, line, 0.58) for line in greedy)
    assert widest < 282


def test_the_address_changes_with_the_cover():
    one = cover_url("b1", "A Title", "Sam Lee", None)
    assert "/books/b1/cover.png?v=" in one
    assert cover_url("b1", "A Title", "Sam Lee", None) == one
    assert cover_url("b1", "Another Title", "Sam Lee", None) != one
    assert cover_url("b1", "A Title", "Sam Lee Park", None) != one
    assert cover_url("b1", "A Title", "Sam Lee", "watercolor/lake") != one


async def _shelved(database, book_id: str, title: str, author: str, status: str = "on_shelf") -> None:
    await database.books.insert_one(
        {
            "_id": book_id,
            "title": title,
            "author_id": f"author-{book_id}",
            "author_name": author,
            "status": status,
        }
    )


async def test_a_cover_is_served_and_cached_for_good_at_its_address(client, database):
    await _shelved(database, "b1", "Check the Slats First", "Ingrid Solberg")
    current = cover_url("b1", "Check the Slats First", "Ingrid Solberg", None).split("/books/")[1]
    found = await client.get(f"/books/{current}")
    assert found.status_code == 200 and found.headers["content-type"] == "image/png"
    assert "immutable" in found.headers["cache-control"]
    stale = await client.get("/books/b1/cover.png?v=old")
    assert stale.status_code == 200 and "immutable" not in stale.headers["cache-control"]
    assert (await client.get("/books/nothing/cover.png")).status_code == 404
    await _shelved(database, "draft", "Not Yet", "Ana Ruiz", status="draft")
    assert (await client.get("/books/draft/cover.png")).status_code == 404


async def test_the_welcome_shelf_holds_members_books_and_a_slot_with_the_name(client, database):
    from trove.books.service import welcome_shelf_books

    await database.users.insert_one(
        {"_id": "new", "first_name": "Bea", "last_name": "Okonkwo", "is_active": True}
    )
    await _shelved(database, "b1", "Check the Slats First", "Ingrid Solberg")
    await _shelved(database, "b2", "Before the First Bell", "Theo Marsh")
    await database.books.insert_one(
        {
            "_id": "own",
            "title": "Mine",
            "author_id": "new",
            "author_name": "Bea Okonkwo",
            "status": "on_shelf",
        }
    )
    for _ in range(5):
        assert "own" not in await welcome_shelf_books(database, "new")
    found = await client.get("/notifications/welcome/new.png?books=b1,b2")
    assert found.status_code == 200
    assert Image.open(BytesIO(found.content)).size == (2 * 356, 2 * 160)
    assert covers.welcome_shelf_size(2) == (356, 160)
    assert (await client.get("/notifications/welcome/nobody.png?books=b1,b2")).status_code == 404


def test_a_title_whose_longest_word_is_too_wide_gets_just_enough_smaller_type():
    k = covers.SCALE
    room = (covers.BOOK_W - 2 * covers.LINE - 18 - 13) * k
    # Every word of an ordinary title fits at the cover's own type, which it keeps.
    assert covers._title_size("A QUIET TRADE", 29 * k, 0.01, room) == 29 * k
    size = covers._title_size("TRANSLATING FOR MY PARENTS", 29 * k, 0.01, room)
    assert size < 29 * k
    widest = covers._width(covers._font(800, size), "TRANSLATING", 0.01 * size)
    # Whole, and only as much smaller as it takes: a pixel more and it would not fit.
    assert widest <= room
    assert covers._width(covers._font(800, size + 1), "TRANSLATING", 0.01 * (size + 1)) > room
