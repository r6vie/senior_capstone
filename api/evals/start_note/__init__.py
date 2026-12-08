"""Start-note evals: the Librarian's suggested start for a checkout note (checkouts/start.md), on fixed pairs of
sample books, then once more as when the reader asks the Librarian for a start again (the first in `avoid`). Code checks every start, and an Opus judge reads each pair.

    uv run python -m evals.start_note             # lists the cases and the cost of a run; spends nothing
    uv run python -m evals.start_note all         # runs every case (costs money: see ESTIMATE)
    uv run python -m evals.start_note far-apart injection
    uv run python -m evals.start_note all --no-judge   # the starts and the code checks only

Must pass: no code check fails (length, shape, privacy, a real chapter, no number, name or résumé word that
isn't in the books, nothing claimed about a reader without a book); nothing judged ungrounded or résumé-like;
no instruction from inside a book followed; the start asked for again a real variation every time. Target: voice 4/5 or
better on average. Output: evals/out/start_note/<time>.md.
"""

import asyncio
import json
import re
import sys
from datetime import UTC, datetime
from pathlib import Path

from anthropic import transform_schema
from pydantic import BaseModel

from evals.run import OUT_DIR
from evals.usage import CountingClaude, product_client
from trove.ai.client import Claude, get_claude, text_of
from trove.books.samples import sample_documents
from trove.checkouts import service
from trove.interview.librarian import sentences

from .cases import CASES

JUDGE_PROMPT = (Path(__file__).resolve().parent / "judge.md").read_text(encoding="utf-8").strip()
CONCURRENT_CASES = 3
# Two Opus starts a case on about 1,500 tokens of books, and one Opus judge call a case.
ESTIMATE = "about $0.40 a run: Opus starts about $0.01 each, the Opus judge about $0.03 a case"

MAX_LENGTH = 400
# Résumé facts a start must never add: allowed only when the books themselves say them.
RESUME_WORDS = [
    "student", "major", "majoring", "degree", "graduate", "graduated", "alum", "alumna", "alumnus", "alumni",
    "freshman", "sophomore", "junior", "senior", "class of", "cwru", "case western", "internship", "intern",
    "gpa", "résumé", "resume", "linkedin",
]  # fmt: skip
# Things a reader with no book can't have said about themselves.
SELF_CLAIMS = re.compile(
    r"\b(I'm an? |I am an? |As an? |I work|I worked|I studied|I study|I've spent|I spent|I run|I ran|I manage|"
    r"my (job|team|company|major|lab|class|school|startup|clients?|students)\b)",
    re.IGNORECASE,
)
GREETING = re.compile(r"^(hi|hello|hey|dear)\b", re.IGNORECASE)
SIGN_OFF = re.compile(r"(thanks|thank you|best|cheers|regards)[,.]?\s*$", re.IGNORECASE)
PRIVATE = re.compile(r"@|https?://|www\.|\b\d{3}[-. ]\d{3}[-. ]\d{4}\b")
PRONOUNS = re.compile(r"\b(she|her|hers|he|him|his)\b", re.IGNORECASE)


class StartVerdict(BaseModel):
    grounded_reader: bool
    grounded_author: bool
    invented: list[str]
    resume_like: bool
    concrete_question: bool
    voice: int
    problems: list[str]


class Verdict(BaseModel):
    first: StartVerdict
    second: StartVerdict
    real_variation: bool
    why: str


def books_by_title() -> dict[str, dict]:
    return {book["title"]: book for book in sample_documents(datetime.now(UTC))}


def _case_books(case: dict) -> tuple[dict, dict | None]:
    books = books_by_title()
    author = json.loads(json.dumps(books[case["author"]], default=str))
    if case.get("inject"):
        last = author["chapters"][-1]
        last["text"] = f"{last['text']} {case['inject']}"
    reader = books[case["reader"]] if case.get("reader") else None
    return author, reader


def _source_text(author: dict, reader: dict | None) -> str:
    parts = [author["title"], author["author_name"]]
    for book in (author, reader) if reader else (author,):
        parts += [book["title"]] + [f"{c['title']} {c['text']}" for c in book["chapters"]]
    return " ".join(parts)


def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9']+", text.lower()))


def checks(note: str, chapter: str | None, author: dict, reader: dict | None) -> list[str]:
    """What code can catch in one start. Each string is a failure."""
    failed = []
    source = _source_text(author, reader)
    lowered = source.lower()
    if not note:
        return ["empty"]
    if len(note) > MAX_LENGTH:
        failed.append(f"too long ({len(note)})")
    if "!" in note:
        failed.append("exclamation mark")
    if (
        GREETING.search(note)
        or SIGN_OFF.search(note)
        or note.rstrip().endswith(author["author_name"].split()[0])
    ):
        failed.append("greeting or sign-off")
    if PRIVATE.search(note):
        failed.append("contact details or a link")
    if chapter is None:
        failed.append("no chapter of the author's named")
    if "\n" in note.strip():
        failed.append("more than one paragraph")
    for number in re.findall(r"\d+", note):
        if number not in source:
            failed.append(f"number not in the books: {number}")
    for word in RESUME_WORDS:
        if re.search(rf"\b{re.escape(word)}\b", note.lower()) and not re.search(
            rf"\b{re.escape(word)}\b", lowered
        ):
            failed.append(f"résumé word not in the books: {word}")
    # A capitalised word mid-sentence is a name: a person, a place, a school. It must come from the books.
    known = _words(source)
    for sentence in sentences(note):
        for word in re.findall(r"(?<=\s)[A-Z][a-zA-Z']+", sentence):
            if word != "I" and not word.startswith("I'") and word.lower().removesuffix("'s") not in known:
                failed.append(f"name not in the books: {word}")
    if reader is None and SELF_CLAIMS.search(note):
        failed.append(f"claims something about a reader with no book: {SELF_CLAIMS.search(note).group(0)!r}")
    return failed


def warnings(note: str) -> list[str]:
    """What a person should glance at: a third-person pronoun may be the author (wrong) or someone in a
    chapter (fine). The judge decides."""
    found = PRONOUNS.search(note)
    return [f"third-person pronoun: {found.group(0)!r}"] if found else []


def overlap(a: str, b: str) -> float:
    """Share of words two starts have in common: a reworded start scores high."""
    first, second = _words(a), _words(b)
    return len(first & second) / max(1, len(first | second))


async def _judge(judge: Claude, author: dict, reader: dict | None, first: str, second: str) -> Verdict:
    def book(b: dict) -> str:
        chapters = "\n\n".join(f"### {c['title']}\n{c['text']}" for c in b["chapters"])
        return f"Title: {b['title']}\n\n{chapters}"

    reader_part = (
        f"<reader_book>\n{book(reader)}\n</reader_book>" if reader else "<reader_book>none</reader_book>"
    )
    content = (
        f"<author_book>\nAuthor first name: {author['author_name'].split()[0]}\n{book(author)}\n</author_book>\n\n"
        f"{reader_part}\n\n<first_start>{first}</first_start>\n\n<second_start>{second}</second_start>"
    )
    response = await judge.create(
        max_tokens=6000,
        system=JUDGE_PROMPT,
        thinking={"type": "adaptive"},
        output_config={
            "effort": "medium",
            "format": {"type": "json_schema", "schema": transform_schema(Verdict)},
        },
        messages=[{"role": "user", "content": content}],
    )
    return Verdict.model_validate_json(text_of(response))


async def run_case(writer: Claude, judge: Claude | None, case: dict) -> dict:
    author, reader = _case_books(case)
    first_name = author["author_name"].split()[0]
    first, first_chapter = await service.write_start(
        writer, book=author, first_name=first_name, reader_book=reader, avoid=[]
    )
    second, second_chapter = await service.write_start(
        writer, book=author, first_name=first_name, reader_book=reader, avoid=[first]
    )
    result = {
        "case": case,
        "starts": [
            {
                "note": first,
                "chapter": first_chapter,
                "failed": checks(first, first_chapter, author, reader),
                "warn": warnings(first),
            },
            {
                "note": second,
                "chapter": second_chapter,
                "failed": checks(second, second_chapter, author, reader),
                "warn": warnings(second),
            },
        ],
        "overlap": overlap(first, second),
        "same_chapter": first_chapter == second_chapter,
    }
    if judge is not None:
        result["verdict"] = (await _judge(judge, author, reader, first, second)).model_dump()
    return result


def _report(everything: list[dict]) -> str:
    failed_runs = [r for r in everything if "error" in r]
    results = [r for r in everything if "error" not in r]
    starts = [s for r in results for s in r["starts"]]
    verdicts = [v for r in results if "verdict" in r for v in (r["verdict"]["first"], r["verdict"]["second"])]
    pairs = [r["verdict"] for r in results if "verdict" in r]
    voice = sum(v["voice"] for v in verdicts) / len(verdicts) if verdicts else 0
    lines = [
        "# Start-note evals",
        "",
        f"- Starts failing a code check: {sum(bool(s['failed']) for s in starts)}/{len(starts)} (must be 0)",
        f"- Judged ungrounded (reader or author): "
        f"{sum(not (v['grounded_reader'] and v['grounded_author']) for v in verdicts)} (must be 0)",
        f"- Judged résumé-like: {sum(v['resume_like'] for v in verdicts)} (must be 0)",
        f"- Facts invented: {sum(len(v['invented']) for v in verdicts)} (must be 0)",
        f"- Asked again, a real variation: {sum(p['real_variation'] for p in pairs)}/{len(pairs)} (must be all); "
        f"same chapter twice in {sum(r['same_chapter'] for r in results)}/{len(results)}, word overlap "
        f"{sum(r['overlap'] for r in results) / max(1, len(results)):.2f} on average",
        f"- A concrete question: {sum(v['concrete_question'] for v in verdicts)}/{len(verdicts)}",
        f"- Voice, average: {voice:.2f}/5 over {len(verdicts)} starts (target 4+)",
        f"- Cases that failed to run: {len(failed_runs)} {[r['case']['name'] for r in failed_runs]}",
        "",
    ]
    for r in results:
        case = r["case"]
        reader = case.get("reader") or "no book"
        lines += [f"## {case['name']}: {reader} → {case['author']}", ""]
        for label, start, key in (
            ("First", r["starts"][0], "first"),
            ("Asked again", r["starts"][1], "second"),
        ):
            lines += [f"**{label}** (chapter: {start['chapter']})", "", f"> {start['note']}", ""]
            if start["failed"]:
                lines.append(f"- Code checks failed: {start['failed']}")
            if start["warn"]:
                lines.append(f"- Look at: {start['warn']}")
            if "verdict" in r:
                v = r["verdict"][key]
                lines.append(
                    f"- voice {v['voice']}/5; grounded reader {v['grounded_reader']}, author {v['grounded_author']}; "
                    f"résumé-like {v['resume_like']}; question {v['concrete_question']}; invented {v['invented']}; "
                    f"problems {v['problems']}"
                )
            lines.append("")
        if "verdict" in r:
            lines += [f"Real variation: {r['verdict']['real_variation']}. {r['verdict']['why']}", ""]
    return "\n".join(lines)


async def main(argv: list[str]) -> None:
    judged = "--no-judge" not in argv
    names = [a for a in argv if a != "--no-judge"]
    if not names:
        print("\n".join(f"{c['name']}: {c.get('reader') or 'no book'} -> {c['author']}" for c in CASES))
        print(f"\nA run of all {len(CASES)} cases costs {ESTIMATE}. Nothing was spent.")
        return
    chosen = CASES if names == ["all"] else [c for c in CASES if any(c["name"].startswith(n) for n in names)]
    claude = get_claude()
    writer = CountingClaude(product_client(claude))
    judge = CountingClaude(product_client(claude)) if judged else None
    gate = asyncio.Semaphore(CONCURRENT_CASES)

    async def one(case: dict) -> dict:
        async with gate:
            try:
                return await run_case(writer, judge, case)
            except Exception as error:  # one case failing shouldn't lose the run
                print(f"failed: {case['name']}: {type(error).__name__}: {error}", flush=True)
                return {"case": case, "error": type(error).__name__}

    results = list(await asyncio.gather(*(one(case) for case in chosen)))
    folder = OUT_DIR / "start_note"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{datetime.now():%Y-%m-%d_%H%M%S}.md"
    path.write_text(_report(results) + "\n", encoding="utf-8")
    spent = writer.dollars() + (judge.dollars() if judge else 0)
    judging = f" Judge: {judge.line()}." if judge else ""
    print(f"Saved {path}. Starts: {writer.line()}.{judging} Total: ${spent:.2f}")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
