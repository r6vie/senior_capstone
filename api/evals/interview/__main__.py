"""Run interview personas in parallel, one Markdown and one JSON file each, and a scorecard for the run:

    uv run python -m evals.interview              # every persona
    uv run python -m evals.interview Mateo Sam    # personas whose name starts with these words

Outputs go to evals/out/interview/<timestamp>/ (git-ignored). Costs money: about 50 cents a persona.
"""

import asyncio
import json
import sys
from datetime import datetime

from evals.interview import CASES, render, run_interview
from evals.interview.grade import scorecard_lines
from evals.run import OUT_DIR
from evals.usage import Gated
from trove.ai.client import get_claude


async def run_one(claude, case: dict, folder) -> dict | None:
    slug = case["name"].split()[0].lower()
    try:
        result = await run_interview(claude, case)
    except Exception as error:  # one persona failing shouldn't lose the others
        (folder / f"{slug}.md").write_text(
            f"## {case['name']}\n\n**Failed:** {type(error).__name__}: {error}\n"
        )
        print(f"failed: {case['name']}: {error}", flush=True)
        return None
    (folder / f"{slug}.md").write_text(f"## {case['name']}\n\n{render(result)}\n", encoding="utf-8")
    (folder / f"{slug}.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
    print(f"done: {case['name']} (${result['scorecard']['cost']:.2f})", flush=True)
    return result


async def main(names: list[str]) -> None:
    cases = [c for c in CASES if not names or any(c["name"].startswith(n) for n in names)]
    folder = OUT_DIR / "interview" / f"{datetime.now():%Y-%m-%d_%H%M%S}"
    folder.mkdir(parents=True, exist_ok=True)
    claude = Gated(get_claude(), at_once=8)
    results = await asyncio.gather(*(run_one(claude, case, folder) for case in cases))
    card = []
    for result in results:
        if result:
            card.append(
                f"## {result['persona']}\n\n"
                + "\n".join(f"- {line}" for line in scorecard_lines(result["scorecard"]))
            )
    (folder / "scorecard.md").write_text("\n\n".join(card) + "\n", encoding="utf-8")
    print(f"Saved {folder}")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
