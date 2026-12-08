"""Interview evals: a simulated member answers the real interview engine, end to end.

    uv run python -m evals.run interview          # one persona at a time, the standard runner
    uv run python -m evals.interview [names...]   # personas in parallel, one file each

Each case runs the whole interview until the Librarian is ready for the reveal (the only way an interview
ends: there is no early finish since 2026-12-07), or until the hard limit if its threads never hold a book,
then drafts the
book, finishes it with the first title, rewrites its last chapter and rewrites the blurb as if the
first chapter were removed. The output is Markdown for a
human to read: the transcript with the private thread ranking, the book, quote checks, flags for
banned question types, and what the persona should have surfaced. Costs money: a few dollars a
persona.
"""

import asyncio
import re
from pathlib import Path

from anthropic import transform_schema
from pydantic import BaseModel

from trove.ai.client import Claude, text_of
from trove.interview import engine
from trove.interview.engine import Turn

from ..lints import BANNED, BLURB_META, HYPE, META, OUT_OF_CHARACTER, lint_questions
from ..usage import CountingClaude, member_client, product_client
from .personas import PERSONAS

CASES = PERSONAS
ANSWERER_PROMPT = (Path(__file__).resolve().parent / "answerer.md").read_text(encoding="utf-8").strip()
# The answerer only plays a part, so it thinks little, on a cheap model (evals/usage.py).
ANSWERER_EFFORT = "low"


class MemberReply(BaseModel):
    answer: str
    skipped: bool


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


async def run_case(claude: Claude, case: dict) -> str:
    counting = CountingClaude(product_client(claude))
    member = CountingClaude(member_client(claude))
    turns: list[Turn] = []
    first_moment = None
    log = []
    threads: list[engine.Thread] = []
    while True:
        # As the app does: the ranking from the question before goes with the next one.
        plan = await engine.plan_turn(counting, turns=turns, resume_text=case["resume"], threads=threads)
        threads = plan.threads
        if first_moment is None and any(t.has_moment for t in plan.threads):
            first_moment = len(turns)
        ranking = " / ".join(
            f"{t.thread} ({t.missing}){' ✓' if t.has_moment and t.quote else ''}" for t in plan.threads[:4]
        )
        flags = [name for name, pattern in BANNED.items() if re.search(pattern, plan.question, re.I | re.S)]
        entry = [f"**Q{len(turns) + 1} [{plan.phase}]** {plan.question}"]
        entry.append(f"<sub>topic: {plan.topic} · threads: {ranking}</sub>")
        if flags:
            entry.append(f"⚠️ flags: {', '.join(flags)}")
        if plan.ready_for_reveal:
            log.append("\n\n".join([*entry, "*(ready for reveal)*"]))
            break
        if len(turns) >= engine.MAX_TURNS:
            # In the app the member now waits at the limit (`at_limit`); here the book is tried anyway.
            log.append("\n\n".join([*entry, "⚠️ *(the hard limit, and the threads still don't hold a book)*"]))
            break
        if engine._running_thin(turns):
            entry.insert(1, "<sub>↻ answers running thin: sharper angle asked for</sub>")
        reply = await answer(member, case, turns, plan.question)
        skipped = reply.skipped or not reply.answer.strip()
        reply = reply.answer.strip()
        entry.append("**A:** *(skips)*" if skipped else f"**A:** {reply}")
        log.append("\n\n".join(entry))
        turns.append(Turn(question=plan.question, answer="" if skipped else reply, phase=plan.phase))

    # As the app does: the titles from their own call, beside the pool.
    titles, draft = await asyncio.gather(
        engine.write_titles(counting, turns=turns), engine.draft_book(counting, turns=turns)
    )
    draft = draft.model_copy(update={"titles": titles})
    title = draft.titles[0].title
    finished = await engine.finish_book(counting, turns=turns, draft=draft)
    book = finished.chapters
    after_removal = await engine.write_blurb(counting, turns=turns, chapters=finished.chapters[1:])

    phases = [t.phase for t in turns]
    asked = engine._questions_asked(turns)
    all_flags = sum(entry.count("⚠️ flags") for entry in log)
    sections = [
        f"**{asked} questions** (sweep {phases.count('sweep')}, dig {phases.count('dig')}, "
        f"shape {phases.count('shape')}); past the usual length: {'⚠️ yes' if asked > engine.MAX_QUESTIONS else 'no'}; "
        f"skips {sum(not t.answer.strip() for t in turns)}; questions flagged {all_flags}; "
        f"grounded pool {len(draft.pool)}, finished {len(book)} chapters.\n\n"
        f"Cost: {counting.line()}; member {member.line()}.",
        f"**First concrete moment:** {first_moment and f'A{first_moment}'}"
        + (" ⚠️ later than Q6" if not first_moment or first_moment > 6 else ""),
        "**Should surface:**\n" + "\n".join(f"- {item}" for item in case["should_surface"]),
        "**Lint:**\n" + "\n".join(f"- {f}" for f in lint_questions(turns) if f.rule != "repeated opener"),
        "### Transcript\n\n" + "\n\n---\n\n".join(log),
        "### Titles\n\n" + "\n".join(f"{n}. **{t.title}**: {t.why}" for n, t in enumerate(draft.titles, 1)),
        "### Pool\n\n" + "\n\n".join(_chapter(c) for c in draft.pool),
        f"### Finished book: {title}\n\n" + "\n\n".join(_chapter(c) for c in book),
        "### Blurbs\n\n"
        + "\n\n".join(
            f"**{label}** ({_blurb_check(text)}):\n> {text}"
            for label, text in [
                ("Draft", draft.blurb or ""),
                (f"Finished: {title}", finished.blurb or ""),
                ("After removing the first chapter", after_removal),
            ]
        ),
    ]
    texts = [c.text for c in [*draft.pool, *book]]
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


def _chapter(chapter: engine.DraftChapter) -> str:
    quotes = "\n".join(f"  > {q}" for q in chapter.quotes)
    return f"- **{chapter.title}**: {chapter.text}\n{quotes}"
