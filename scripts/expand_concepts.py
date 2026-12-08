#!/usr/bin/env python3
"""Write search concepts for the books on the shelf that need them. Dry run unless --write.

    python3 scripts/expand_concepts.py                  # your dev database, dry run
    python3 scripts/expand_concepts.py --write          # your dev database, saved
    python3 scripts/expand_concepts.py --write --all    # every book again
    python3 scripts/expand_concepts.py --live --write   # trove_prod, at release only
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

if __name__ == "__main__":
    command = ["uv", "run", "python", "-m", "trove.expand_concepts", *sys.argv[1:]]
    sys.exit(subprocess.run(command, cwd=ROOT / "api").returncode)
