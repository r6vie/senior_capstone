"""The one-off move from strata designs to their watercolour repaintings (trove/migrate_designs.py)."""

from trove.books import migrations as books


async def test_each_strata_design_becomes_its_repainting_and_nothing_else_changes(database):
    await database.books.insert_many(
        [
            {"_id": "lake", "author_id": "a1", "design": "strata/lake"},
            {"_id": "city", "author_id": "a2", "design": "strata/city"},
            {"_id": "chosen", "author_id": "a3", "design": "watercolor/mesa"},
            {"_id": "none", "author_id": "a4", "design": None},
            {"_id": "unset", "author_id": "a5"},
        ]
    )
    assert await books.strata_designs(database, dry_run=True) == 2
    assert (await database.books.find_one({"_id": "lake"}))["design"] == "strata/lake"

    assert await books.strata_designs(database) == 2
    designs = {book["_id"]: book.get("design") async for book in database.books.find({})}
    assert designs == {
        "lake": "watercolor/mountain-lake",
        "city": "watercolor/lakefront",
        "chosen": "watercolor/mesa",
        "none": None,
        "unset": None,
    }
    # Safe to run again.
    assert await books.strata_designs(database) == 0
