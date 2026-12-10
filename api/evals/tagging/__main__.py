import asyncio
import sys

from evals.tagging import main

raise SystemExit(asyncio.run(main(sys.argv[1:])))
