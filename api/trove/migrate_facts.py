"""One-off, 2026-12-09: hidden search facts become short phrases with kinds (discovery/facts.py). Stored facts are
rewritten in the new shape, and each member with a book has their interview answers read again under the new rule
(Haiku, about a twentieth of a cent each). Safe to run again.

    python3 scripts/migrate_facts.py --dry-run   # count what would change; writes and reads nothing
    python3 scripts/migrate_facts.py             # your own dev database (MONGODB_DATABASE)
    python3 scripts/migrate_facts.py --live      # trove_prod, at release only

Until it has run, the API reads facts in the first shape as phrases, so deploy and migration may come in either
order. The partner books' facts come from their seed files: seeding them again writes the new shape.
"""

import asyncio
import sys

from trove.ai.client import get_claude
from trove.core.config import get_settings
from trove.core.database import connect
from trove.discovery import facts
from trove.interview.facts import reread_answers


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
        verb = "Would" if dry_run else "Did"
        members, spent = await reread_answers(database, get_claude(), dry_run=dry_run)
        records = await facts.upgrade_stored(database, dry_run=dry_run)
        print(f"{settings.mongodb_database}: {verb} read {members} members' answers again (${spent:.4f}).")
        print(f"{settings.mongodb_database}: {verb} rewrite {records} books' facts as phrases.")
    finally:
        await client.close()
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(dry_run="--dry-run" in sys.argv, live="--live" in sys.argv)))
