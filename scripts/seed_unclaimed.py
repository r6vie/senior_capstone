#!/usr/bin/env python3
"""Seed books for people who haven't joined Trove yet, from a folder of one JSON file per person.

    python3 scripts/seed_unclaimed.py FOLDER                  # dry run on your dev database: checks and prints
    python3 scripts/seed_unclaimed.py FOLDER --write          # add or update them (safe to run again)
    python3 scripts/seed_unclaimed.py FOLDER --write --tag    # and tag them for search (one AI call per book)
    python3 scripts/seed_unclaimed.py --remove [--write]      # remove every book this added, and its claim record

On the live site add --live, with MONGODB_DATABASE=trove_prod. The file format and an example are in
api/trove/books/unclaimed.py and api/trove/books/unclaimed_example/.
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

if __name__ == "__main__":
    # The folder may be given relative to where you are; the module runs from api/.
    arguments = [str(Path(arg).resolve()) if not arg.startswith("-") else arg for arg in sys.argv[1:]]
    command = ["uv", "run", "python", "-m", "trove.books.seed_unclaimed", *arguments]
    sys.exit(subprocess.run(command, cwd=ROOT / "api").returncode)
