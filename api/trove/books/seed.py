"""Add the sample books to your own dev database. Run it with `python3 scripts/seed.py [--remove] [--live]`."""

import asyncio
import sys

from trove.books.samples import remove_samples, seed_samples
from trove.books.service import ensure_indexes
from trove.core.config import get_settings
from trove.core.database import connect


async def main(remove: bool, live: bool) -> int:
    settings = get_settings()
    if not settings.mongodb_uri:
        print("Set MONGODB_URI in .env first.", file=sys.stderr)
        return 1
    # Samples belong in a developer's own database. The live one takes them only when asked by name, for a demo.
    if live:
        if settings.mongodb_database != "trove_prod":
            print("--live seeds only trove_prod: set MONGODB_DATABASE=trove_prod.", file=sys.stderr)
            return 1
    elif not settings.mongodb_database.startswith("trove_dev"):
        print(
            "Refusing to seed: MONGODB_DATABASE must start with trove_dev (or pass --live).", file=sys.stderr
        )
        return 1
    client = connect(settings.mongodb_uri)
    try:
        database = client[settings.mongodb_database]
        if remove:
            print(f"Removed {await remove_samples(database)} sample books.")
        else:
            await ensure_indexes(database)
            print(f"Seeded {await seed_samples(database)} sample books.")
    finally:
        await client.close()
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(remove="--remove" in sys.argv, live="--live" in sys.argv)))
