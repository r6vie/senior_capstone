"""Fit seed files written before the new book page to it, without writing them again:

    uv run python -m trove.talks.refit FOLDER [--write]

For each FOLDER/<key>.json: contents lines for its chapters, topics cut to four of at most 40 characters, the summary
cut to 300 characters and the title to 60 where they run longer (all from the book's own words, books/lines.py, one
Haiku call a book), and `sources` for the line under the plate, from the notes the file was written from. Without
--write it only says what each file needs. A file that still doesn't validate is left as it was and reported.
"""

import asyncio
import json
import sys
from pathlib import Path

from trove.ai.client import get_claude
from trove.backfill_book_lines import Needs
from trove.books import lines
from trove.books.models import MAX_TOPIC, MAX_TOPICS
from trove.books.unclaimed import SeedPerson
from trove.interview.engine import MAX_BLURB, MAX_BOOK_TITLE
from trove.talks.seed import kind_of
from trove.talks.sources import SourceInfo

AT_ONCE = 5


def needs_of(person: dict) -> Needs:
    topics = person.get("ask_me_about") or []
    return Needs(
        lines=[str(n) for n, c in enumerate(person["chapters"]) if not c.get("contents_line")],
        topics=not topics or len(topics) > MAX_TOPICS or any(len(topic) > MAX_TOPIC for topic in topics),
        summary=len(person["blurb"]) > MAX_BLURB,
        title=len(person["title"]) > MAX_BOOK_TITLE,
    )


def sources_from(person: dict) -> list[dict]:
    written_from = (person.get("source") or {}).get("written_from") or []
    found = [SourceInfo.model_validate(source) for source in written_from]
    return [
        {"name": s.publication, "url": s.url, "year": s.year, "kind": kind_of(s)}
        for s in found
        if s.publication
    ]


async def refit(claude, person: dict, needs: Needs) -> tuple[dict, float]:
    book = {
        "title": person["title"],
        "blurb": person["blurb"],
        "ask_me_about": person.get("ask_me_about"),
        "chapters": [
            {"id": str(n), "title": c["title"], "text": c["text"]} for n, c in enumerate(person["chapters"])
        ],
    }
    found = await lines.fit(
        claude, book, lines=needs.lines, topics=needs.topics, summary=needs.summary, title=needs.title
    )
    fitted = {**person, "chapters": [dict(c) for c in person["chapters"]]}
    for n, chapter in enumerate(fitted["chapters"]):
        if line := found.lines.get(str(n)):
            chapter["contents_line"] = line
    if found.topics:
        fitted["ask_me_about"] = found.topics
    if found.summary:
        fitted["blurb"] = found.summary
    if found.title:
        fitted["title"] = found.title
    if not fitted.get("sources") and (sources := sources_from(person)):
        fitted["sources"] = [{k: v for k, v in s.items() if v is not None} for s in sources]
    return fitted, found.cost


async def fit_all(people: dict[str, dict]) -> tuple[dict[str, dict | str], float]:
    """Each person fitted (a seed file's dict), or why not (a string)."""
    claude = get_claude()
    gate = asyncio.Semaphore(AT_ONCE)
    spent = 0.0

    async def one(person: dict) -> dict | str:
        nonlocal spent
        async with gate:
            try:
                fitted, cost = await refit(claude, person, needs_of(person))
            except Exception as error:  # one file failing shouldn't stop the rest
                return f"failed, {type(error).__name__}: {error}"
        spent += cost
        try:
            return SeedPerson.model_validate(fitted).model_dump(mode="json", exclude_none=True)
        except ValueError as error:
            still = needs_of(fitted).describe()
            return f"still doesn't fit ({still}); left as it was. {str(error).splitlines()[0]}"

    results = await asyncio.gather(*(one(person) for person in people.values()))
    return dict(zip(people, results, strict=True)), spent


def main(paths: list[Path], write: bool) -> int:
    people = {path: json.loads(path.read_text(encoding="utf-8")) for path in paths}
    if not write:
        for path, person in people.items():
            print(f"- {path.stem}: {needs_of(person).describe() or 'nothing'}")
        print("\nDry run: nothing called, nothing written (--write does both).")
        return 0
    results, spent = asyncio.run(fit_all(people))
    for path, result in results.items():
        if isinstance(result, str):
            print(f"- {path.stem}: {result}")
            continue
        path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"- {path.stem}: fitted")
    print(f"\nTotal ${spent:.3f}")
    return 0


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args or args[0].startswith("--"):
        print(__doc__, file=sys.stderr)
        raise SystemExit(2)
    folder = Path(args[0])
    files = sorted(p for p in folder.glob("*.json") if not p.name.endswith(".unseedable.json"))
    raise SystemExit(main(files, "--write" in args))
