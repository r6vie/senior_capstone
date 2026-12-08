import asyncio
import sys

from evals.start_note import main

asyncio.run(main(sys.argv[1:]))
