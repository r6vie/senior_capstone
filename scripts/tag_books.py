#!/usr/bin/env python3
"""Tag every book on the shelf for the Librarian's catalogue. Dry run unless --write.

    python3 scripts/tag_books.py --samples         # the sample shelf, printed; no database
    python3 scripts/tag_books.py                   # your dev database, dry run
    python3 scripts/tag_books.py --write           # your dev database, saved book by book
    python3 scripts/tag_books.py --write --missing # only the books with no tags yet
    python3 scripts/tag_books.py --live --write    # trove_prod, at release only
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

if __name__ == "__main__":
    command = ["uv", "run", "python", "-m", "trove.tag_books", *sys.argv[1:]]
    sys.exit(subprocess.run(command, cwd=ROOT / "api").returncode)
