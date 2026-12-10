"""One-off, 2026-12-05: a chapter's `summary` and `body` become one `text`. Safe to run again.

    python3 scripts/migrate_chapter_text.py --dry-run   # count what would change; writes nothing
    python3 scripts/migrate_chapter_text.py             # your own dev database (MONGODB_DATABASE)
    python3 scripts/migrate_chapter_text.py --live      # trove_prod, at release only

Until it has run, the code still reads the old shape, so the order of deploy and migration doesn't matter.
"""

import asyncio
import sys

from trove.books import migrations as books
from trove.core.config import get_settings
from trove.core.database import connect
from trove.interview import migrations as interview


async def main(*, dry_run: bool, live: bool) -> int:
    settings = get_settings()
    if not settings.mongodb_uri:
        print("Set MONGODB_URI in .env first.", file=sys.stderr)
        return 1
    if (settings.mongodb_database == "trove_prod") != live:
        print("The live database needs --live, and --live works only on trove_prod.", file=sys.stderr)
        return 1
    client = connect(settings.mongodb_uri)
    try:
        database = client[settings.mongodb_database]
        verb = "Would change" if dry_run else "Changed"
        print(
            f"{settings.mongodb_database}: {verb} {await books.chapter_text(database, dry_run=dry_run)} books."
        )
        changed = await interview.chapter_text(database, dry_run=dry_run)
        print(f"{settings.mongodb_database}: {verb} {changed} interviews.")
    finally:
        await client.close()
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(dry_run="--dry-run" in sys.argv, live="--live" in sys.argv)))
