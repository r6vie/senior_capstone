#!/usr/bin/env python3
"""One-off, 2026-12-05: turn each chapter's `summary` and `body` into one `text`. Safe to run again.

    python3 scripts/migrate_chapter_text.py --dry-run   # count only
    python3 scripts/migrate_chapter_text.py             # your own dev database
    python3 scripts/migrate_chapter_text.py --live      # MONGODB_DATABASE=trove_prod, at release only
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

if __name__ == "__main__":
    command = ["uv", "run", "python", "-m", "trove.migrate_chapter_text", *sys.argv[1:]]
    sys.exit(subprocess.run(command, cwd=ROOT / "api").returncode)
