"""The shelf brings checkouts up to date at most once a minute per process (speed pass, 2026-12-08), not on every
read; an expired request still never holds a copy."""

from datetime import UTC, datetime, timedelta

from tests.test_checkouts import book, check_out, member
from trove.checkouts import service


def shelf_ids(response) -> list[str]:
    return [card["id"] for card in response.json()["books"]]


async def test_shelf_reads_sweep_at_most_once_a_minute(client, database, monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr(service.time, "monotonic", lambda: clock[0])
    sweeps = []
    original = service._refresh

    async def counted(database, scope):
        sweeps.append(scope)
        await original(database, scope)

    monkeypatch.setattr(service, "_refresh", counted)
    await member(client, database, "Maya")
    for _ in range(5):
        assert (await client.get("/books")).status_code == 200
    assert sweeps == [{}]
    clock[0] += service.SHELF_SWEEP_SECONDS - 1
    await client.get("/books")
    assert len(sweeps) == 1
    clock[0] += 1
    await client.get("/books")
    assert len(sweeps) == 2


async def test_an_expired_request_frees_its_copy_before_the_sweep(client, database, monkeypatch):
    await database.books.insert_one(book("lent", "author-l", copies=1))
    _, sam = await member(client, database, "Sam")
    checkout = (await check_out(client, sam, "lent")).json()
    # The sweep has just run, so the next shelf read won't write.
    await client.get("/books")
    assert "lent" not in shelf_ids(await client.get("/books"))

    past = datetime.now(UTC) - timedelta(minutes=1)
    await database.checkouts.update_one({"_id": checkout["id"]}, {"$set": {"expires_at": past}})
    assert "lent" in shelf_ids(await client.get("/books"))
    # Not closed yet in the database: the shelf only counted it out.
    assert (await database.checkouts.find_one({"_id": checkout["id"]}))["status"] == "requested"
    # Reading the checkout itself still closes it at once.
    assert (await client.get("/checkouts", headers=sam)).status_code == 200
    assert (await database.checkouts.find_one({"_id": checkout["id"]}))["status"] == "expired"
