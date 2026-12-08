import asyncio
import sys

from evals.search import main

sys.exit(asyncio.run(main(sys.argv[1:])))
