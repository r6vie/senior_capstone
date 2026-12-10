#!/usr/bin/env python3
"""Seed books for people who haven't joined Trove yet, from a folder of one JSON file per person.

    python3 scripts/seed_unclaimed.py FOLDER                  # dry run on your dev database: checks and prints
    python3 scripts/seed_unclaimed.py FOLDER --write          # add or update them (safe to run again)
    python3 scripts/seed_unclaimed.py FOLDER --write --tag    # and tag them for search (one AI call per book)
    python3 scripts/seed_unclaimed.py --remove KEY [KEY...] [--write]  # remove these people's books and claims
    python3 scripts/seed_unclaimed.py --remove --all [--write]         # remove every book this added
    python3 scripts/seed_unclaimed.py --unforget KEY [KEY...] [--write]  # let removed people be seeded again

A removed person, or one whose claimed book was deleted with their account, stays gone: seeding skips them
until --unforget.

The dry run warns when a name matches a member or another book's author, and lists seeded books whose file is gone.

On the live site add --live, with MONGODB_DATABASE=trove_prod. The file format and an example are in
api/trove/books/unclaimed.py and api/trove/books/unclaimed_example/.
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

if __name__ == "__main__":
    # The folder may be given relative to where you are; the module runs from api/. Words after --remove or
    # --unforget are keys.
    arguments, keys = [], False
    for arg in sys.argv[1:]:
        if arg.startswith("-"):
            keys = arg in ("--remove", "--unforget")
        arguments.append(arg if arg.startswith("-") or keys else str(Path(arg).resolve()))
    command = ["uv", "run", "python", "-m", "trove.books.seed_unclaimed", *arguments]
    sys.exit(subprocess.run(command, cwd=ROOT / "api").returncode)
