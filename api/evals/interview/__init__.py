"""Interview evals: a simulated member answers the real interview engine, end to end.

    uv run python -m evals.run interview          # one persona at a time, the standard runner
    uv run python -m evals.interview [names...]   # personas in parallel, one file each, plus a scorecard

Each case runs the interview the way the app does (service.ask_next_question and write_draft): the Librarian
asks until it is ready for the reveal or reaches the hard stop (12 answered or 16 turns); a member short of
6 answers at the stop pauses once and answers on; at the stop with nothing quotable the member goes to
come-back-later. While each answer is "typed", the red pen looks at it after each sentence, as the app does. Then the
three titles and the pool (a shorter book allowed), and the finished inside with its blurb.

The output is Markdown for a human to read (the transcript with the private thread ranking and the marks,
the book, the quote checks, flags for banned question types and what the persona should have surfaced),
and a JSON record with the scorecard from grade.py, for comparing runs. Costs money: about 50 cents
a persona (2026-12-08).
"""

import asyncio
import inspect
import re
from pathlib import Path

from anthropic import transform_schema
from pydantic import BaseModel

from trove.ai.client import Claude, text_of
from trove.interview import ahead, engine, librarian, resume_terms, silence
from trove.interview.engine import Turn

from ..lints import BLURB_META, HYPE, META, OUT_OF_CHARACTER, lint_questions
from ..usage import CountingClaude, member_client, on_model, product_client
from .grade import grade, scorecard_lines
from .label import label_threads
from .personas import PERSONAS

CASES = PERSONAS
ANSWERER_PROMPT = (Path(__file__).resolve().parent / "answerer.md").read_text(encoding="utf-8").strip()
# The answerer only plays a part, so it thinks little, on a cheap model (evals/usage.py).
ANSWERER_EFFORT = "low"
# Stands in for the interview's id, which salts the résumé-term hashes.
SALT = "eval"


class MemberReply(BaseModel):
    answer: str
    skipped: bool


# Whether the engine under test keeps a map of the member (the generalist interviewer, 2026-12-09). The same
# harness runs the interviewer before it, for comparisons.
KEEPS_A_MAP = "breadth" in inspect.signature(engine.plan_turn).parameters


def fixed_order(case: dict) -> list[ahead.Opener]:
    """The fixed questions in the order this persona meets them: one of the three first, as the app picks at
    random (here fixed per persona, so two runs compare), the others on skips, then the fallback."""
    openers = list(ahead.openers().values())
    start = sum(map(ord, case["name"])) % len(openers)
    order = openers[start:] + openers[:start]
    fallback = ahead.fixed(getattr(ahead, "FALLBACK", ""))
    return order + ([fallback] if fallback else [])


async def answer(claude: Claude, persona: dict, turns: list[Turn], question: str) -> MemberReply:
    asked = question + '\n\n(A quiet "Skip" button is always on screen.)'
    content = (
        f"<profile>\n{persona['profile'].strip()}\n</profile>\n\n"
        f"{engine._transcript(turns)}\n\n<newest_question>\n{asked}\n</newest_question>"
    )
    for _ in range(2):
        response = await claude.create(
            max_tokens=4000,
            system=ANSWERER_PROMPT,
            thinking={"type": "adaptive"},
            output_config={
                "effort": ANSWERER_EFFORT,
                "format": {"type": "json_schema", "schema": transform_schema(MemberReply)},
            },
            messages=[{"role": "user", "content": content}],
        )
        reply = MemberReply.model_validate_json(text_of(response))
        if not re.search(OUT_OF_CHARACTER, reply.answer, re.I):
            return reply
    # A player's reasoning saved as the member's words would become quotable material for the book.
    raise ValueError(f"The simulated member broke character: {reply.answer[:120]!r}")


async def red_pen(claude: Claude, turns: list[Turn], number: int, *, callback_used: bool = False) -> dict:
    """The red pen on answer `number` (1-based) as the member types it, the way service.read_notes calls it:
    a look each time a sentence ends, carrying the marks that still hold, then the quick look after Send if
    the sent words weren't read yet. Silent answers get nothing."""
    turn = turns[number - 1]
    marks: list[librarian.Mark] = []
    looked_at = ""
    calls = 0
    text = ""
    for sentence in librarian.sentences(turn.answer):
        text = f"{text} {sentence}".strip()
        if silence.is_silent(text):
            return {"silent": True, "marks": [], "by": "pattern", "looks": calls}
        if calls >= librarian.MAX_CALLS_PER_ANSWER or librarian.nothing_to_read(looked_at, text):
            continue
        calls += 1
        looked_at = text
        try:
            notes = await librarian.look(claude, _context(turns, number, text, marks, callback_used))
        except Exception as error:  # the app degrades to keeping what holds; the eval says so
            return {"silent": False, "marks": [m.model_dump() for m in marks], "error": f"{error}"[:200]}
        if notes.silent:
            return {"silent": True, "marks": [], "by": "model", "looks": calls}
        marks = notes.marks
    if turn.answer.strip() != looked_at.strip():
        calls += 1
        notes = await librarian.look(
            claude, _context(turns, number, turn.answer, marks, callback_used), quick=True
        )
        if notes.silent:
            return {"silent": True, "marks": [], "by": "model", "looks": calls}
        marks = notes.marks
    marks = librarian.marks_that_hold(marks, turn.answer)
    return {"silent": False, "marks": [m.model_dump() for m in marks], "by": "model", "looks": calls}


def _context(
    turns: list[Turn], number: int, text: str, marks: list, callback_used: bool = False
) -> librarian.Context:
    return librarian.Context(
        question=turns[number - 1].question,
        question_number=number,
        setting="the interview",
        earlier=turns[: number - 1],
        silent_turns=[],
        answer=text,
        pasted=False,
        marks=marks,
        callback_used=callback_used or any(m.callback for m in marks),
    )


def _leaks(resume: str | None, turns: list[Turn]):
    if not resume:
        return engine._never
    terms = resume_terms.only_in_resume(
        resume_terms.resume_terms(resume, SALT), [t.answer for t in turns], SALT
    )
    return lambda text: resume_terms.mentions(text, terms, SALT)


async def run_interview(claude: Claude, case: dict) -> dict:
    """The whole run as data: what was asked and answered, the marks, the book and what it cost."""
    counting = CountingClaude(product_client(claude))
    member = CountingClaude(member_client(claude))
    notes = CountingClaude(on_model(claude, librarian.NOTES_MODEL))
    turns: list[Turn] = []
    steps: list[dict] = []
    looks: list[asyncio.Task] = []
    threads: list[engine.Thread] = []
    breadth: list = []
    paused_at_limit = False
    quotes_from: int | None = None
    outcome = None
    closing = None
    # As in the app: a fixed first question, and on skips the bank's next one, with no AI call; an answer, or a
    # skip on the last of them, hands over to the interviewer. (The app writes questions 2 and 3 while the one
    # before is answered; here every question is written after its answer.)
    bank = fixed_order(case)
    on_bank = True
    while True:
        answered = sum(1 for t in turns if t.answer.strip())
        if len(turns) >= engine.MAX_TURNS and answered < engine.MIN_ANSWERS and not paused_at_limit:
            # The app pauses here once (at_limit); "Keep answering" asks on until MIN_ANSWERS.
            paused_at_limit = True
            steps.append({"event": "paused at the limit with too few answers; the member keeps answering"})
        if (
            answered >= engine.MIN_ANSWERS
            and engine.at_stop(turns)
            and quotes_from is None
            and not engine.quotable(turns)
        ):
            outcome = "come back later (nothing quotable at the stop)"
            break
        more_material = quotes_from is not None and not engine.quotable(turns[quotes_from:])
        fixed = bank[len(turns)] if on_bank and len(turns) < len(bank) else None
        if fixed is not None:
            plan = engine.TurnPlan(
                threads=threads,
                phase="sweep",
                question=fixed.question,
                topic=fixed.topic,
                ready_for_reveal=False,
                **({"breadth": breadth, "area": ""} if KEEPS_A_MAP else {}),
            )
        else:
            shown = bank[: len(turns)]
            extra = {
                "opened": bank[0].area,
                "skipped": [o.area for o, t in zip(shown, turns, strict=False) if not t.answer.strip()],
            }
            if KEEPS_A_MAP:
                extra["breadth"] = breadth
            plan = await engine.plan_turn(
                counting,
                turns=turns,
                resume_text=case["resume"],
                threads=threads,
                more_material=more_material,
                **extra,
            )
            threads = plan.threads
            breadth = getattr(plan, "breadth", [])
        step = {
            "n": len(turns) + 1,
            "phase": plan.phase,
            "question": plan.question,
            "topic": plan.topic,
            "threads": [t.model_dump() for t in plan.threads],
            "thin": engine._running_thin(turns),
            "fixed": fixed is not None,
            "area": getattr(plan, "area", None) or None,
            "breadth": [e.model_dump() for e in breadth],
        }
        if plan.ready_for_reveal:
            closing = plan.question
            step["closing"] = True
            steps.append(step)
            outcome = "reveal"
            break
        if len(turns) >= engine.MAX_TURNS_EVER:
            steps.append(step)
            outcome = "ran past every limit (an engine bug)"
            break
        if len(turns) < case.get("skip_first", 0):
            reply = MemberReply(answer="", skipped=True)
        else:
            reply = await answer(member, case, turns, plan.question)
        skipped = reply.skipped or not reply.answer.strip()
        turns.append(
            Turn(
                question=plan.question,
                answer="" if skipped else reply.answer.strip(),
                phase=plan.phase,
                **({"area": step["area"]} if KEEPS_A_MAP else {}),
            )
        )
        on_bank = on_bank and fixed is not None and skipped
        step["answer"] = turns[-1].answer
        steps.append(step)
        if not skipped:
            looks.append(asyncio.create_task(_look_at(notes, turns, len(turns), step)))
    await asyncio.gather(*looks)
    labelling = CountingClaude(on_model(claude, librarian.NOTES_MODEL))

    result = {
        "persona": case["name"],
        "resume": case["resume"],
        "should_surface": case["should_surface"],
        "outcome": outcome,
        "closing": closing,
        "turns": [t.model_dump() for t in turns],
        "steps": steps,
    }
    if outcome == "reveal":
        leaks = _leaks(case["resume"], turns)
        pool_task = asyncio.create_task(
            engine.draft_book(counting, turns=turns, leaks=leaks, min_chapters=engine.MIN_SHORT_CHAPTERS)
        )
        try:
            titles = await engine.write_titles(
                counting, turns=turns, leaks=leaks, min_chapters=engine.MIN_SHORT_CHAPTERS
            )
        except engine.NotEnoughMaterial:
            pool_task.cancel()
            result["outcome"] = "come back later (the titles found nothing quotable)"
        else:
            draft = (await pool_task).model_copy(update={"titles": titles})
            finished = await engine.finish_book(counting, turns=turns, draft=draft, leaks=leaks)
            result["book"] = {
                "titles": [t.model_dump() for t in titles],
                "pool": [c.model_dump() for c in draft.pool],
                "chapters": [c.model_dump() for c in finished.chapters],
                "blurbs": {"draft": draft.blurb or "", "finished": finished.blurb or ""},
            }
    # One cheap labelling pass, the same for any interviewer, for the breadth and depth measures in grade.py.
    result["labels"] = (await label_threads(labelling, turns)).model_dump()
    result["cost"] = {
        "product": counting.dollars(),
        "member": member.dollars(),
        "red_pen": notes.dollars(),
        "labels": labelling.dollars(),
        "lines": [counting.line(), member.line(), notes.line(), labelling.line()],
    }
    result["scorecard"] = grade(result)
    return result


async def _look_at(notes: Claude, turns: list[Turn], number: int, step: dict) -> None:
    step["red_pen"] = await red_pen(notes, turns, number)


async def run_case(claude: Claude, case: dict) -> str:
    return render(await run_interview(claude, case))


def render(result: dict) -> str:
    turns = [Turn(**t) for t in result["turns"]]
    log = []
    for step in result["steps"]:
        if "event" in step:
            log.append(f"*({step['event']})*")
            continue
        ranking = " / ".join(
            f"{t['thread']} ({t['missing']}){' ✓' if t['has_moment'] and t['quote'] else ''}"
            for t in step["threads"][:4]
        )
        kind = (
            "fixed"
            if step.get("fixed")
            else step["phase"] + (f" · {step['area']}" if step.get("area") else "")
        )
        entry = [f"**Q{step['n']} [{kind}]** {step['question']}"]
        entry.append(f"<sub>topic: {step['topic']} · threads: {ranking}</sub>")
        if step.get("breadth"):
            entry.append(
                "<sub>map: " + " / ".join(f"{e['name']} ({e['kind']})" for e in step["breadth"]) + "</sub>"
            )
        if step.get("thin"):
            entry.insert(1, "<sub>↻ answers running thin: sharper angle asked for</sub>")
        if step.get("closing"):
            entry.append("*(ready for reveal)*")
        elif "answer" in step:
            entry.append(f"**A:** {step['answer']}" if step["answer"] else "**A:** *(skips)*")
            pen = step.get("red_pen")
            if pen and pen.get("silent"):
                entry.append("✎ *(silent)*")
            elif pen and pen.get("error"):
                entry.append(f"✎ ⚠️ {pen['error']}")
            elif pen:
                entry.append(
                    "✎ "
                    + (
                        " · ".join(f"{m['move']} “{m['anchor']}” → {m['note']}" for m in pen["marks"])
                        or "*(no mark)*"
                    )
                )
        log.append("\n\n".join(entry))
    card = result["scorecard"]
    sections = [
        f"**Outcome:** {result['outcome']}",
        "**Scorecard:**\n" + "\n".join(f"- {line}" for line in scorecard_lines(card)),
        "Cost: " + "; ".join(result["cost"]["lines"]),
        "**Should surface:**\n" + "\n".join(f"- {item}" for item in result["should_surface"]),
        "**Lint:**\n" + "\n".join(f"- {f}" for f in lint_questions(turns) if f.rule != "repeated opener"),
        "### Transcript\n\n" + "\n\n---\n\n".join(log),
    ]
    book = result.get("book")
    if book:
        title = book["titles"][0]["title"]
        sections += [
            "### Titles\n\n"
            + "\n".join(f"{n}. **{t['title']}**: {t['why']}" for n, t in enumerate(book["titles"], 1)),
            "### Pool\n\n" + "\n\n".join(_chapter(c) for c in book["pool"]),
            f"### Finished book: {title}\n\n" + "\n\n".join(_chapter(c) for c in book["chapters"]),
            "### Blurbs\n\n"
            + "\n\n".join(
                f"**{label}** ({_blurb_check(text)}):\n> {text}" for label, text in book["blurbs"].items()
            ),
        ]
        texts = [c["text"] for c in [*book["pool"], *book["chapters"]]]
        meta = [m for text in texts for m in re.findall(META, text, re.I)]
        sections.insert(1, f"**Meta phrasing in chapter texts:** {len(meta)} ({', '.join(meta) or 'none'})")
    return "\n\n".join(sections)


def _blurb_check(blurb: str) -> str:
    sentences = len(re.findall(r"[.!?](\s|$)", blurb.strip()))
    first_person = bool(re.search(r"\b(I|my|me)\b", blurb))
    flags = [
        f"{name}: {', '.join(found)}"
        for name, pattern in [("meta", BLURB_META), ("hype", HYPE)]
        if (found := re.findall(pattern, blurb, re.I))
    ]
    if not 2 <= sentences <= 4:
        flags.append(f"{sentences} sentences")
    if not first_person:
        flags.append("not first person")
    return f"{len(blurb)} chars" + (f", ⚠️ {'; '.join(flags)}" if flags else ", ok")


def _chapter(chapter: dict) -> str:
    quotes = "\n".join(f"  > {q}" for q in chapter["quotes"])
    return f"- **{chapter['title']}**: {chapter['text']}\n{quotes}"
