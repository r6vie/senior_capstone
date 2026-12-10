"""Indirect searches, with and without the searcher's own book: the Librarian's pick, fit and lines, saved as JSON
for a side-by-side (Josef, 2026-12-08: "teaching Czech" should find a second-language classroom by understanding,
not by a rule).

    uv run python -m evals.search.personal out.json             # about 24 searches, a few Haiku calls each

The shelf is the sample books plus the alumni shelf, with search concepts (cached in evals/out/search). Every
person and book in it is invented. On code from before the searcher existed, the searches with one run without it.
"""

import asyncio
import inspect
import json
import sys
import time
from pathlib import Path

from evals.search import alumni, catalog, search_concepts
from trove.ai.client import get_claude
from trove.discovery import ask, instant

QUERIES = [
    "I want to start teaching Czech",
    "teaching Czech",
    "how do I teach my little brother to code",
    "I keep translating for my grandparents at appointments",
    "nobody comes to my club meetings",
    "I want to sell my mom's hot sauce",
    "my accent makes me nervous in interviews",
    "how do I tell my advisor my project isn't working",
    # Ambiguous on their own: who is asking should change the pick.
    "how do I explain things better",
    "I'm nervous about my first one",
    "how do I keep up with school and a job",
]

# Invented members searching, as their own book would describe them to the Librarian.
SEARCHERS = {
    "Tomas (born in Brno, CS junior, tutors)": {
        "title": "Debugging Out Loud",
        "blurb": "Growing up in Brno, moving to Ohio at fourteen, and learning that explaining code is half of writing it.",
        "chapters": [
            "Learning English from compiler errors",
            "Tutoring the intro CS lab",
            "Why I still count in Czech",
        ],
    },
    "Dana (nursing senior, EMT)": {
        "title": "Calm in the Back of the Rig",
        "blurb": "Three years as a volunteer EMT while studying nursing, and what panic teaches you about patience.",
        "chapters": [
            "The first call I froze on",
            "Talking to families in the hallway",
            "Night shifts and exams",
        ],
    },
}

# Each search with no searcher, and the language ones with each searcher.
WITH_SEARCHER = {
    "I want to start teaching Czech",
    "my accent makes me nervous in interviews",
    "nobody comes to my club meetings",
    "how do I explain things better",
    "I'm nervous about my first one",
    "how do I keep up with school and a job",
}


async def one(claude, books, index, query, searcher_name, takes_searcher):
    kwargs = {"index": index}
    if searcher_name and takes_searcher:
        kwargs["searcher"] = ask.searcher_text(SEARCHERS[searcher_name])
    titles = {c["id"]: (b["title"], c["title"]) for b in books for c in b["chapters"]}
    out = {"query": query, "searcher": searcher_name, "events": []}
    start = time.monotonic()
    async for event in ask.librarian(claude, books, query, **kwargs):
        event = dict(event)
        if event["type"] == "words":
            continue
        if event["type"] == "pick":
            event["book"], event["chapter"] = titles.get(event["chapter_id"], ("?", "?"))
        event["at"] = round(time.monotonic() - start, 1)
        out["events"].append(event)
    return out


async def main(argv):
    books = catalog() + alumni.books()
    found = await search_concepts(books)
    index = instant.Index(books, concepts=found)
    claude = ask.on_ask_model(get_claude())
    takes_searcher = "searcher" in inspect.signature(ask.librarian).parameters
    runs = [(q, None) for q in QUERIES] + [(q, s) for q in QUERIES if q in WITH_SEARCHER for s in SEARCHERS]
    limit = asyncio.Semaphore(4)

    async def guarded(q, s):
        async with limit:
            return await one(claude, books, index, q, s, takes_searcher)

    results = await asyncio.gather(*(guarded(q, s) for q, s in runs))
    return results


def save(path: str, results: list[dict]) -> int:
    Path(path).write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(results)} searches -> {path}")
    return 0


if __name__ == "__main__":
    sys.exit(save(sys.argv[1], asyncio.run(main(sys.argv[1:]))))
