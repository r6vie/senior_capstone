"""The red pen alone, again, over saved interview runs: a cheap loop for tuning interview/notes.md.

    uv run python -m evals.interview.pen evals/out/interview/<run>/          # every persona in the run
    uv run python -m evals.interview.pen evals/out/interview/<run>/sam.json

The questions and answers are the saved ones; only the marks are new. Prints each run's red-pen scorecard
and every mark, and writes <name>.pen.json beside it. Costs cents (the notes model is Haiku).
"""

import asyncio
import json
import sys
from pathlib import Path

from evals.interview import red_pen
from evals.interview.grade import grade
from evals.usage import CountingClaude, Gated, on_model
from trove.ai.client import get_claude
from trove.interview import librarian
from trove.interview.engine import Turn


async def again(claude, path: Path, result: dict) -> tuple[str, dict]:
    turns = [Turn(**t) for t in result["turns"]]
    by_number = {s["n"]: s for s in result["steps"] if "answer" in s}
    # One answer after another, as the member writes them, so the interview's one callback carries over.
    used = False
    for n, step in by_number.items():
        if step["answer"]:
            step["red_pen"] = await red_pen(claude, turns, n, callback_used=used)
            used = used or any(m.get("callback") for m in step["red_pen"]["marks"])
    pen = grade(result)["red_pen"]
    lines = [
        f"## {result['persona']}",
        f"{pen['marks']} marks on {pen['answers']} answers, no mark on {pen['no_mark_share']:.0%}; moves {pen['moves']}; silent {pen['silent']}; errors {pen['errors']}; contact "
        f"answers {pen['contact_answers']} with {pen['marks_on_contact_answers']} marks; tics {pen['tics']}; "
        f"about the book {pen['meta']}; names {pen['asks_names']}",
    ]
    for n, step in by_number.items():
        marks = step.get("red_pen", {}).get("marks", [])
        lines += [f"  A{n}: {m['move']} '{m['anchor']}' → {m['note']}" for m in marks]
    return "\n".join(lines), result


async def main(files: list[Path]) -> None:
    notes = CountingClaude(Gated(on_model(get_claude(), librarian.NOTES_MODEL), at_once=6))
    runs = [json.loads(f.read_text(encoding="utf-8")) for f in files]
    done = await asyncio.gather(*(again(notes, f, run) for f, run in zip(files, runs, strict=True)))
    for path, (report, result) in zip(files, done, strict=True):
        print(report, end="\n\n")
        path.with_suffix(".pen.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(notes.line())


def _files(paths: list[str]) -> list[Path]:
    files = []
    for name in paths:
        path = Path(name)
        files += sorted(f for f in path.glob("*.json") if ".pen" not in f.name) if path.is_dir() else [path]
    return files


if __name__ == "__main__":
    asyncio.run(main(_files(sys.argv[1:])))
