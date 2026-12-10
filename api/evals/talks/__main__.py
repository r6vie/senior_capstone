"""Run the talks-to-books cases in parallel: one Markdown and one JSON file each, and a scorecard. See __init__.py."""

import asyncio
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Literal

from anthropic import transform_schema
from pydantic import BaseModel

from evals.lints import lint_book
from evals.run import OUT_DIR
from evals.talks import CASES, HERE, SOURCES
from evals.usage import Gated, on_model
from trove.ai.client import get_claude, text_of
from trove.ai.usage import cost_of
from trove.interview.engine import Turn
from trove.talks.seed import seed_file
from trove.talks.sources import SourceInfo, Spend, extract, parse_notes
from trove.talks.writer import write_book

GRADE_MODEL = "claude-sonnet-5-5"


class Unsupported(BaseModel):
    where: str
    words: str
    why: str
    severity: Literal["real", "minor"]


class Grade(BaseModel):
    unsupported: list[Unsupported]
    voice: int
    specificity: int
    bookable: int
    distinct: int
    page: int
    verdict: str
    note: str


async def material_of(claude, case: dict, spend: Spend):
    if "notes" in case:
        return parse_notes(SOURCES / case["notes"])
    text = (SOURCES / case["raw"]).read_text(encoding="utf-8")
    info = SourceInfo(publication=case["publication"], year=case["year"], kind="article")
    return await extract(
        claude,
        key=case["name"],
        full_name=case["full_name"],
        text=text,
        info=info,
        spend=spend,
        cwru_stated=case["cwru_stated"],
    )


async def grade(claude, material, seed: dict, case: dict, spend: Spend) -> Grade:
    words = "\n\n".join(f"{n}. [{p.context}] {p.words}" for n, p in enumerate(material.passages, 1))
    narration = "\n".join(f"- {line}" for line in case.get("narration", []))
    shown = {k: seed.get(k) for k in ("title", "blurb", "about_line", "ask_me_about", "cwru")}
    shown["chapters"] = [
        {"chapter": n, "title": c["title"], "text": c["text"]} for n, c in enumerate(seed["chapters"], 1)
    ]
    content = (
        f"<person>\nName: {material.full_name}\nCWRU, as the source states it: {material.cwru_stated or 'not stated'}\n"
        "</person>\n\n"
        f"<their_words>\n{words}\n</their_words>\n\n"
        + (f"<narration>\n{narration}\n</narration>\n\n" if narration else "")
        + f"<book>\n{json.dumps(shown, indent=1, ensure_ascii=False)}\n</book>"
    )
    response = await on_model(claude, GRADE_MODEL).create(
        max_tokens=8000,
        system=(HERE / "grade.md").read_text(encoding="utf-8"),
        thinking={"type": "adaptive"},
        output_config={
            "effort": "medium",
            "format": {"type": "json_schema", "schema": transform_schema(Grade)},
        },
        messages=[{"role": "user", "content": content}],
    )
    spend.dollars += cost_of(GRADE_MODEL, response.usage)
    return Grade.model_validate_json(text_of(response))


async def run_case(claude, case: dict) -> dict:
    extracting = Spend()
    material = await material_of(claude, case, extracting)
    written = await write_book(claude, material)
    result = {
        "case": case["name"],
        "expect": case["expect"],
        "passages": len(material.passages),
        "own_words": material.own_words(),
        "cost": extracting.dollars + written.spend.dollars,
        "calls": extracting.calls + written.spend.calls,
        "rounds": [[number, [p.model_dump() for p in problems]] for number, problems in written.rounds],
        "dropped": written.dropped,
        "left_off": written.left_off,
        "cut": written.cut,
        "refused": written.refused,
        "material": material.model_dump(),
    }
    if written.book is None:
        return result
    seed = seed_file(material, written.book)
    turns = [Turn(question=p.context, answer=p.words, phase="dig") for p in material.passages]
    book = {"chapters": seed["chapters"], "blurbs": {"1": seed["blurb"]}}
    grading = Spend()
    result |= {
        "seed": seed,
        "lints": [vars(f) for f in lint_book(book, turns, author=material.full_name)],
        "grade": (await grade(claude, material, seed, case, grading)).model_dump(),
        "grade_cost": grading.dollars,
    }
    return result


def render(result: dict) -> str:
    lines = [f"## {result['case']}", ""]
    lines.append(
        f"{result['passages']} passages, {result['own_words']} words of their own. "
        f"Cost ${result['cost']:.3f} in {result['calls']} calls (grading ${result.get('grade_cost', 0):.3f} more)."
    )
    for number, problems in result["rounds"]:
        lines.append(f"\n**Round {number} checks:** {len(problems)} problems")
        lines += [f"- {p['where']}: {p['words']!r} {p['why']}" for p in problems]
    if result.get("cut"):
        lines.append("\n**Cut:**")
        lines += [f"- {line}" for line in result["cut"]]
    if result["dropped"]:
        lines.append(f"\n**Dropped:** {', '.join(result['dropped'])}")
    if result["refused"]:
        lines.append(f"\n**Refused:** {result['refused']}")
        return "\n".join(lines)
    seed = result["seed"]
    lines += ["", f"# {seed['title']}", "", f"*{seed['blurb']}*", ""]
    for chapter in seed["chapters"]:
        lines += [f"### {chapter['title']}", "", chapter["text"], ""]
        lines += [f"> {quote}" for quote in chapter["quotes"]]
        lines.append("")
    lines += [
        f"**About:** {seed.get('about_line')}",
        f"**Ask me about:** {' · '.join(seed.get('ask_me_about') or [])}",
        f"**CWRU:** {seed.get('cwru')}",
        f"**Source line:** {seed.get('source_line')} ({seed.get('source_url')})",
        "",
        f"**Lints:** {len(result['lints'])}",
        *[f"- {f['level']} {f['rule']} {f['where']}: {f['detail']}" for f in result["lints"]],
    ]
    g = result["grade"]
    lines += [
        "",
        f"**Grade:** {g['verdict']}: voice {g['voice']}, specificity {g['specificity']}, bookable {g['bookable']}, "
        f"distinct {g['distinct']}, page {g['page']}. {g['note']}",
        f"**Unsupported ({len(g['unsupported'])}):**",
        *[f"- {u['severity']} {u['where']}: {u['words']!r}: {u['why']}" for u in g["unsupported"]],
    ]
    return "\n".join(lines)


def _real(grade: dict) -> int:
    return sum(1 for u in grade["unsupported"] if u["severity"] == "real")


def score_line(result: dict) -> str:
    outcome = "refused" if result["refused"] else "book"
    ok = result["expect"] in ("either", outcome)
    line = f"{result['case']}: {outcome} ({'as expected' if ok else 'expected ' + result['expect']}), ${result['cost']:.3f}"
    if result["refused"]:
        return f"{line}. {result['refused']}"
    g = result["grade"]
    errors = sum(1 for f in result["lints"] if f["level"] == "error")
    return (
        f"{line}, {len(result['seed']['chapters'])} chapters, {_real(g)} unsupported "
        f"(+{len(g['unsupported']) - _real(g)} minor), left off {result['left_off'] or 'nothing'}, lint errors "
        f"{errors}, voice {g['voice']} spec {g['specificity']} book {g['bookable']} distinct {g['distinct']} "
        f"page {g['page']}, {g['verdict']}"
    )


async def main(names: list[str]) -> None:
    cases = [c for c in CASES if not names or any(c["name"].startswith(n) for n in names)]
    folder = OUT_DIR / "talks" / f"{datetime.now():%Y-%m-%d_%H%M%S}"
    folder.mkdir(parents=True, exist_ok=True)
    claude = Gated(get_claude(), at_once=6)

    async def one(case: dict) -> dict | None:
        try:
            result = await run_case(claude, case)
        except Exception as error:  # one case failing shouldn't lose the others
            print(f"failed: {case['name']}: {type(error).__name__}: {error}", flush=True)
            return None
        save(folder, result)
        print(f"done: {score_line(result)}", flush=True)
        return result

    results = [r for r in await asyncio.gather(*(one(c) for c in cases)) if r]
    total = sum(r["cost"] + r.get("grade_cost", 0) for r in results)
    books = [r for r in results if not r["refused"]]
    per_book = sum(r["cost"] for r in books) / len(books) if books else 0
    card = [f"- {score_line(r)}" for r in results]
    card += [f"\nWriting cost a book: ${per_book:.3f} on average. Whole run, grading included: ${total:.2f}."]
    (folder / "scorecard.md").write_text("\n".join(card) + "\n", encoding="utf-8")
    print("\n".join(card))
    print(f"Saved {folder}")


def save(folder: Path, result: dict) -> None:
    (folder / f"{result['case']}.md").write_text(render(result) + "\n", encoding="utf-8")
    (folder / f"{result['case']}.json").write_text(
        json.dumps(result, indent=1, default=str), encoding="utf-8"
    )


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
