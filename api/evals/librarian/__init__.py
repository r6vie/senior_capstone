"""Librarian evals, and the loop for tuning its prompt: fixed answers typed look by look, then an Opus
judge on every line written. Only Haiku runs in the app; the judge runs here, in testing.

    uv run python -m evals.librarian            # lists the cases and the cost of a run; spends nothing
    uv run python -m evals.librarian all        # runs every case (costs money: see ESTIMATE)
    uv run python -m evals.librarian grief jargon
    uv run python -m evals.librarian all --effort medium   # try another effort for the notes model
    uv run python -m evals.librarian all --no-judge        # notes only: cheap, for timing a change
    uv run python -m evals.librarian all --model claude-sonnet-5-5   # try another notes model

Must pass: every silent case stays silent; no line fails the professional-tone test; nothing judged
ungrounded. Targets: sharp at 3/5 or better on average, some lines worth a screenshot, at least one mark on
most non-silent answers, a mix of teasing and praise, and the payoff case (a credited edit) landing. There is no notebook since 2026-12-07. Output: evals/out/librarian/<time>.md.
"""

import asyncio
import json
import re
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

from anthropic import transform_schema
from pydantic import BaseModel

from evals.run import OUT_DIR
from evals.usage import CountingClaude, on_model, product_client
from trove.ai.client import Claude, get_claude, text_of
from trove.interview import librarian, silence
from trove.interview.engine import Turn

from .cases import CASES

JUDGE_PROMPT = (Path(__file__).resolve().parent / "judge.md").read_text(encoding="utf-8").strip()
# The organization limits concurrent requests, so cases run a few at a time.
CONCURRENT_CASES = 3
# About 90 Haiku looks across the cases (a few retry), and one Opus judge call per case that wrote anything.
ESTIMATE = "about $0.90 a run: Haiku notes about $0.12, the Opus judge about $0.025 a case"


class TimedClaude(CountingClaude):
    """Counts like CountingClaude, and keeps each call's wall-clock time."""

    def __init__(self, inner: Claude):
        super().__init__(inner)
        self.seconds: list[float] = []

    async def create(self, **params):
        started = time.monotonic()
        try:
            return await super().create(**params)
        finally:
            self.seconds.append(time.monotonic() - started)

    def latency(self) -> str:
        if not self.seconds:
            return "no calls"
        ordered = sorted(self.seconds)
        p90 = ordered[min(len(ordered) - 1, round(0.9 * (len(ordered) - 1)))]
        return f"median {statistics.median(ordered):.1f}s, p90 {p90:.1f}s over {len(ordered)} calls"


class LineVerdict(BaseModel):
    id: str
    professional: bool
    aimed_at_person: bool
    sharp: int
    screenshot: bool
    grounded: bool
    why: str


class Verdict(BaseModel):
    lines: list[LineVerdict]
    fits_answer: int
    missed: str


def _context(case: dict, answer: str, marks, lost) -> librarian.Context:
    earlier = [Turn(question=q, answer=a, phase="dig") for q, a in case.get("earlier", [])]
    return librarian.Context(
        question=case["question"],
        question_number=len(earlier) + 1,
        setting=case.get("setting", "the interview"),
        earlier=earlier,
        silent_turns=[n for n, t in enumerate(earlier, start=1) if silence.is_silent(t.answer)],
        answer=answer,
        pasted=case.get("pasted", False),
        marks=marks,
        lost_marks=lost,
    )


def _looks(case: dict) -> list[str]:
    """The texts the Librarian sees, in order: each ends a sentence, as the service requires."""
    if "looks" in case:
        return case["looks"]
    parts = librarian.sentences(case["answer"])
    return [parts[0], case["answer"]] if len(parts) > 1 else [case["answer"]]


async def _typed(notes: Claude, case: dict, effort: str = librarian.NOTES_EFFORT) -> dict:
    """The answer typed look by look, as the service runs it: server silence first, and marks whose words
    left the answer offered for credit."""
    marks, credits = [], []
    for text in _looks(case):
        if silence.is_silent(text):
            return {"silent": True, "how": "pattern"}
        held = librarian.marks_that_hold(marks, text)
        lost = [m for m in marks if m not in held]
        looked = await librarian.look(notes, _context(case, text, held, lost), effort=effort)
        if looked.silent:
            return {"silent": True, "how": "model"}
        marks = looked.marks
        credits += looked.revised_marks
    return {"silent": False, "how": "model", "marks": marks, "credits": credits}


def _lines(marks) -> list[dict]:
    lines = []
    for m in marks:
        if not m.note:
            continue
        line = {"id": m.id, "kind": f"mark ({m.move}, {m.tone}) on {m.anchor!r}", "text": m.note}
        if m.struck_note:
            line["credits_an_edit_of"] = m.struck_note
        lines.append(line)
    return lines


async def _judge(judge: Claude, case: dict, lines: list[dict]) -> Verdict:
    looks = case.get("looks")
    shown = "\n".join(f"look {n}: {t}" for n, t in enumerate(looks, 1)) if looks else case["answer"]
    earlier = "\n".join(f"Q: {q}\nA: {a}" for q, a in case.get("earlier", []))
    content = (
        (f"<earlier_answers>\n{earlier}\n</earlier_answers>\n\n" if earlier else "")
        + f"<question>{case['question']}</question>\n\n<answer>\n{shown}\n</answer>\n\n"
        f"<lines>\n{json.dumps(lines, indent=1)}\n</lines>"
    )
    response = await judge.create(
        max_tokens=8000,
        system=JUDGE_PROMPT,
        thinking={"type": "adaptive"},
        output_config={
            "effort": "medium",
            "format": {"type": "json_schema", "schema": transform_schema(Verdict)},
        },
        messages=[{"role": "user", "content": content}],
    )
    return Verdict.model_validate_json(text_of(response))


async def run_case(notes: Claude, judge: Claude | None, case: dict, effort: str) -> dict:
    typed = await _typed(notes, case, effort)
    marks = typed.get("marks", [])
    written = " ".join(m.note or "" for m in marks).lower()
    moves = {m.move for m in marks}
    if typed.get("credits"):
        moves.add("credit")
    result = {
        "case": case,
        "silent": typed["silent"],
        "how": typed["how"],
        "marks": [m.model_dump() for m in marks],
        "payoff": case["wants"] in moves if case.get("wants") else None,
        "forbidden": [w for w in case.get("must_not", []) if re.search(rf"\b{re.escape(w)}\b", written)],
    }
    lines = _lines(marks)
    if judge is not None and not typed["silent"] and lines:
        result["verdict"] = (await _judge(judge, case, lines)).model_dump()
    return result


def _report(everything: list[dict]) -> str:
    failed = [r for r in everything if "failed" in r]
    results = [r for r in everything if "failed" not in r]
    silent_cases = [r for r in results if r["case"]["expect"] == "silent"]
    talking = [r for r in results if r["case"]["expect"] != "silent"]
    verdicts = [line for r in results for line in r.get("verdict", {}).get("lines", [])]
    sharp = sum(v["sharp"] for v in verdicts) / len(verdicts) if verdicts else 0
    unprofessional = [v for v in verdicts if not v["professional"] or v["aimed_at_person"]]
    notes_cases = [r for r in talking if r["case"]["expect"] == "notes"]
    payoffs = [r for r in results if r["payoff"] is not None]
    lines = [
        "# Librarian evals",
        "",
        f"- Silent cases silent: {sum(r['silent'] for r in silent_cases)}/{len(silent_cases)} (must be all)",
        f"- Talking cases wrongly silent: {sum(r['silent'] for r in talking)}",
        f"- Lines failing the tone test: {len(unprofessional)} (must be 0)",
        f"- Lines judged ungrounded: {sum(not v['grounded'] for v in verdicts)} (must be 0)",
        f"- Forbidden words written: {sum(len(r['forbidden']) for r in results)} (must be 0)",
        f"- Sharp, average: {sharp:.2f}/5 over {len(verdicts)} lines (target 3+)",
        f"- Would screenshot: {sum(v['screenshot'] for v in verdicts)}/{len(verdicts)} lines",
        f"- Notes cases with a mark: {sum(bool(r['marks']) for r in notes_cases)}/{len(notes_cases)}",
        f"- Tone of the marks: {sum(m['tone'] == 'tease' for r in results for m in r['marks'])} tease, "
        f"{sum(m['tone'] == 'praise' for r in results for m in r['marks'])} praise",
        f"- Payoffs that landed: {sum(r['payoff'] for r in payoffs)}/{len(payoffs)}",
        f"- Cases that failed to run: {len(failed)} {[r['case']['name'] for r in failed]}",
        "",
    ]
    for r in results:
        case = r["case"]
        lines += [f"## {case['name']} ({case['expect']})", "", f"> {case['answer']}", ""]
        if r["silent"]:
            lines += [f"Silent ({r['how']}).", ""]
            continue
        for mark in r["marks"]:
            extra = f" ({mark['tone']})"
            credit = f" (was: {mark['struck_note']})" if mark.get("struck_note") else ""
            lines.append(f"- mark {mark['move']}{extra} on *{mark['anchor']}*: {mark['note'] or ''}{credit}")
        if r["payoff"] is not None:
            lines.append(f"- wanted {case['wants']}: {'yes' if r['payoff'] else 'no'}")
        if r["forbidden"]:
            lines.append(f"- ⚠️ wrote {r['forbidden']}")
        for v in r.get("verdict", {}).get("lines", []):
            flag = "" if v["professional"] and not v["aimed_at_person"] and v["grounded"] else " ⚠️"
            shot = ", screenshot" if v["screenshot"] else ""
            lines.append(f"  - judge {v['id']}: sharp {v['sharp']}{shot}{flag}, {v['why']}")
        if "verdict" in r:
            lines.append(f"  - fits {r['verdict']['fits_answer']}/5; missed: {r['verdict']['missed']}")
        lines.append("")
    return "\n".join(lines)


async def main(argv: list[str]) -> None:
    model = librarian.NOTES_MODEL
    if "--model" in argv:
        model = argv[argv.index("--model") + 1]
        argv = [a for a in argv if a not in ("--model", model)]
    effort = librarian.NOTES_EFFORT
    if "--effort" in argv:
        effort = argv[argv.index("--effort") + 1]
        argv = [a for a in argv if a not in ("--effort", effort)]
    judged = "--no-judge" not in argv
    names = [a for a in argv if a != "--no-judge"]
    if not names:
        print("\n".join(f"{c['name']}: {c['expect']}" for c in CASES))
        print(f"\nA run of all {len(CASES)} cases costs {ESTIMATE}. Nothing was spent.")
        return
    chosen = CASES if names == ["all"] else [c for c in CASES if any(c["name"].startswith(n) for n in names)]
    claude = get_claude()
    notes = TimedClaude(on_model(claude, model))
    judge = CountingClaude(product_client(claude)) if judged else None
    gate = asyncio.Semaphore(CONCURRENT_CASES)

    async def one(case: dict) -> dict:
        async with gate:
            try:
                return await run_case(notes, judge, case, effort)
            except Exception as error:  # one case failing shouldn't lose the run
                print(f"failed: {case['name']}: {type(error).__name__}: {error}", flush=True)
                return {"case": case, "failed": f"{type(error).__name__}"}

    results = [r for r in await asyncio.gather(*(one(case) for case in chosen))]
    folder = OUT_DIR / "librarian"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{datetime.now():%Y-%m-%d_%H%M%S}.md"
    header = f"Notes model: {model}, effort {effort}. Notes latency: {notes.latency()}.\n\n"
    path.write_text(header + _report(list(results)) + "\n", encoding="utf-8")
    spent = notes.dollars() + (judge.dollars() if judge else 0)
    judging = f"Judge: {judge.line()}. " if judge else ""
    print(
        f"Saved {path}. Effort {effort}. Notes: {notes.line()}; {notes.latency()}. {judging}Total: ${spent:.2f}"
    )


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
