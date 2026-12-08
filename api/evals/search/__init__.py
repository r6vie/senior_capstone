"""Search evals: fixed searches against the sample books, each with the chapters that answer it (cases.py).

    uv run python -m evals.search                # literal search (today's) vs instant search; free
    uv run python -m evals.search --ask          # also the Librarian, one or two Haiku calls a case (ESTIMATE)
    uv run python -m evals.search --ask --only "start a company" premed

Scores for word search, per kind of search and overall:
- found@1 and found@3: an expected chapter (or, for a name, the book) is first, or in the first three.
- clean: a "none" case returns nothing.
For the Librarian (every case, streamed as a route would; a name costs no call): whether it asks on vague needs, answers
clear ones and says nothing fits on "none"; whether its picks hold an expected chapter, before and after one
reply to its question; pick precision; on "near" cases, a near pick of the expected book under a heading that
says it's near; on names, only that author's book; on `plenty`, no near padding; quotes shown that aren't in
their chapter (must be 0); time to the
decision and to the first verified pick; and cost, from the usage ledger. Output: evals/out/search/<time>.md.
"""

import asyncio
import statistics
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

from evals.run import OUT_DIR
from trove.ai.client import get_claude
from trove.ai.usage import read_ledger
from trove.books.samples import sample_documents
from trove.books.service import chapter_text
from trove.core.config import get_settings
from trove.discovery import ask, instant, service

from .cases import CASES

ESTIMATE = "about $0.015 a run: one Haiku call a case, two when it asks, the shelf read from the cache"


def catalog() -> list[dict]:
    return sample_documents(datetime.now(UTC))


def _found(case: dict, picks: list[tuple[str, str | None]], within: int, *, book_only: bool = False) -> bool:
    """Whether an expected (book, chapter) is in the first `within` picks. A None chapter expects the book;
    `book_only` counts the right book with another of its chapters too."""
    for book, chapter in picks[:within]:
        for want_book, want_chapter in case["expect"]:
            if book == want_book and (book_only or want_chapter is None or chapter == want_chapter):
                return True
    return False


def _literal(books: list[dict], query: str) -> list[tuple[str, str | None]]:
    """Today's search: every word must appear. It returns books, so the chapter is the one its excerpt is from."""
    terms = service._query_terms(query)
    matches = [(m[0], b, m[1]) for b in books if (m := service._search_match(b, terms)) is not None]
    matches.sort(key=lambda item: (-item[0], item[1]["title"].casefold()))
    picks = []
    for _, book, excerpt in matches:
        chapter = next(
            (c["title"] for c in book["chapters"] if excerpt.strip("…")[:60] in " ".join(c["text"].split())),
            None,
        )
        picks.append((book["title"], chapter))
    return picks


def _instant(index: instant.Index, query: str) -> list[tuple[str, str | None]]:
    return [(r["book"]["title"], r["chapter"]["title"]) for r in index.search(query)]


def score(results: dict[str, list[tuple[str, str | None]]]) -> dict[str, dict[str, str]]:
    """found@1, found@3, book@3 (the right book, any chapter) and clean, by kind of search and overall."""
    table: dict[str, dict[str, str]] = {}
    kinds = ["need", "vague", "keyword", "name", "variant", "none", "all"]
    for kind in kinds:
        # Near topics share no word with their book by definition: only the Librarian is scored on them.
        cases = [c for c in CASES if (kind == "all" and c["kind"] != "near") or c["kind"] == kind]
        answered = [c for c in cases if c["kind"] != "none"]
        empty = [c for c in cases if c["kind"] == "none"]
        row = {}
        if answered:
            for within in (1, 3):
                hits = sum(_found(c, results[c["query"]], within) for c in answered)
                row[f"found@{within}"] = f"{hits}/{len(answered)}"
            books = sum(_found(c, results[c["query"]], 3, book_only=True) for c in answered)
            row["book@3"] = f"{books}/{len(answered)}"
        if empty:
            row["clean"] = f"{sum(not results[c['query']] for c in empty)}/{len(empty)}"
        table[kind] = row
    return table


def _table(name: str, table: dict[str, dict[str, str]]) -> list[str]:
    columns = ["found@1", "found@3", "book@3", "clean"]
    lines = [f"## {name}", "", f"| kind | {' | '.join(columns)} |", "|---" * (len(columns) + 1) + "|"]
    for kind, row in table.items():
        lines.append(f"| {kind} | " + " | ".join(row.get(c, "") for c in columns) + " |")
    return [*lines, ""]


def _quoted(book: dict, chapter_id: str, sentence: str) -> bool:
    chapter = next(c for c in book["chapters"] if c["id"] == chapter_id)
    return service._normalize(sentence) in service._normalize(chapter_text(chapter))


def _spent(since: str) -> float:
    """What the ledger recorded for the Librarian since `since` (an ISO time)."""
    log = get_settings().ai_usage_log
    if not log:
        return 0.0
    entries = read_ledger(Path(log))
    return sum(e["cost_usd"] for e in entries if e["time"] >= since and e["prompt"] == "discovery/ask")


async def _search(claude, books, need, **reply) -> dict:
    """One streamed search: its events, and when each kind first arrived."""
    started, seen = time.monotonic(), {}
    events = []
    async for event in ask.librarian(claude, books, need, **reply):
        seen.setdefault(event["type"], time.monotonic() - started)
        events.append(event)
    return {"events": events, "seconds": seen}


def _picks(result: dict, by_id: dict) -> list[tuple[str, str]]:
    return [
        (by_id[e["book_id"]]["title"], e["chapter_title"]) for e in result["events"] if e["type"] == "pick"
    ]


def _expected_decision(case: dict) -> str | None:
    if case["kind"] == "none":
        return "nothing"
    if case["kind"] in ("near", "name"):
        return "answer"
    if case.get("ask") == "may":
        return None
    return "ask" if case["kind"] == "vague" else "answer"


def _median(values: list[float]) -> str:
    return f"{statistics.median(values):.2f}s" if values else "-"


async def run_ask(books: list[dict], only: list[str]) -> tuple[list[str], list[str]]:
    """The Librarian on every case: one search, and on a question, a second with its first choice. A name is
    answered in code, with no call."""
    claude = ask.on_ask_model(get_claude())
    since = datetime.now(UTC).isoformat()
    by_id = {b["_id"]: b for b in books}
    lines = ["## The Librarian, case by case", ""]
    tally = {"decision": [0, 0], "found": [0, 0], "after_reply": [0, 0], "precise": [0, 0], "nothing": [0, 0]}
    tally |= {"near": [0, 0], "names": [0, 0], "unpadded": [0, 0]}
    first_pick, decided, asked_at, totals, unverified, rejected, calls = [], [], [], [], 0, 0, 0
    failed = emptied = unheld = 0
    # The first call writes the shelf to the cache; it's timed apart from the rest.
    warm = await _search(claude, books, "a warm-up need about anything")
    calls += 1
    for case in CASES:
        if only and not any(o.casefold() in case["query"].casefold() for o in only):
            continue
        result = await _search(claude, books, case["query"])
        calls += case["kind"] != "name"
        events = result["events"]
        decision = events[-1]["decision"]
        rejected += events[-1]["rejected"]
        failed += events[-1]["failed"]
        first = next(e["decision"] for e in events if e["type"] in ("decision", "done"))
        emptied += first != "nothing" and decision == "nothing"
        # A question that didn't hold up against the shelf is asked again for an answer: a second call.
        retried = first == "ask" and sum(e["type"] == "decision" for e in events) > 1
        unheld += retried
        # A first "nothing" looks next door with a second call.
        looked_next_door = first == "nothing" or (retried and decision == "nothing")
        calls += retried + looked_next_door
        decided.append(result["seconds"].get("decision", result["seconds"]["done"]))
        totals.append(result["seconds"]["done"])
        if "pick" in result["seconds"]:
            first_pick.append(result["seconds"]["pick"])
        expected = _expected_decision(case)
        if expected:
            tally["decision"][1] += 1
            tally["decision"][0] += decision == expected
        lines.append(f"**{case['query']}** ({case['kind']}): {decision}, {result['seconds']['done']:.1f}s")
        picks = _picks(result, by_id)
        question = next((e for e in events if e["type"] == "question"), None)
        promised: set[str] = set()
        if question:
            asked_at.append(result["seconds"]["question"])
            labels = " / ".join(f"{o['label']} ({o['token']})" for o in question["options"])
            lines.append(
                f"- asks ({question['kind']}, “{question['need_token']}”): {question['question']} [{labels}]"
            )
            choice = question["options"][0]["label"]
            # The choice promised these books, so after it they are a fair answer too.
            promised = {by_id[i]["title"] for i in question["options"][0]["book_ids"]}
            follow = await _search(claude, books, case["query"], question=question["question"], reply=choice)
            calls += 1
            rejected += follow["events"][-1]["rejected"]
            if "pick" in follow["seconds"]:
                first_pick.append(follow["seconds"]["pick"])
            events = events + follow["events"]
            picks = _picks(follow, by_id)
            lines.append(f"- after “{choice}”: {follow['events'][-1]['decision']}")
        for event in events:
            if event["type"] == "pick":
                unverified += not _quoted(by_id[event["book_id"]], event["chapter_id"], event["sentence"])
                title = by_id[event["book_id"]]["title"]
                lines.append(
                    f"  - {title} / {event['chapter_title']}: “{event['sentence']}” — {event['why']}"
                )
        shown = [e for e in events if e["type"] == "pick"]
        heading = next((e["heading"] for e in events if e["type"] == "heading"), "")
        if heading:
            lines.append(f"- heading: {heading}")
        if shown:
            lines.append(f"- matches: {', '.join(e['match'] for e in shown)}")
        if case["kind"] == "near":
            tally["near"][1] += 1
            tally["near"][0] += bool(
                shown
                and all(e["match"] == "near" for e in shown)
                and _found(case, picks, 3)
                and ask._ADMITS.search(heading)
            )
        if case["kind"] == "name":
            tally["names"][1] += 1
            tally["names"][0] += bool(picks) and {p[0] for p in picks} <= {b for b, _ in case["expect"]}
        if case.get("plenty"):
            tally["unpadded"][1] += 1
            tally["unpadded"][0] += bool(shown) and all(e["match"] == "exact" for e in shown)
        if case["kind"] == "none":
            tally["nothing"][1] += 1
            tally["nothing"][0] += not picks
        elif case["kind"] == "vague" and question:
            tally["after_reply"][1] += 1
            tally["after_reply"][0] += _found(case, picks, 3) or any(p[0] in promised for p in picks)
        elif case["kind"] != "vague" or case.get("ask") == "may":
            tally["found"][1] += 1
            tally["found"][0] += _found(case, picks, 3)
        if case["kind"] != "none":
            fair = {*case["expect"], *case.get("also", [])}
            # A fair (book, None) means any chapter of that book.
            fair |= {(title, None) for title in promised}
            tally["precise"][0] += sum(p in fair or (p[0], None) in fair for p in picks)
            tally["precise"][1] += len(picks)
        lines.append("")
    spent = _spent(since)
    summary = [
        "## The Librarian",
        "",
        "| measure | score |",
        "|---|---|",
        f"| asks on vague needs, answers clear ones, nothing on none | {'/'.join(map(str, tally['decision']))} |",
        f"| clear needs: an expected chapter in the picks | {'/'.join(map(str, tally['found']))} |",
        f"| vague needs, after one reply: an expected chapter | {'/'.join(map(str, tally['after_reply']))} |",
        f"| pick precision: picks that are an expected or fair chapter | {'/'.join(map(str, tally['precise']))} |",
        f"| no answer: nothing shown | {'/'.join(map(str, tally['nothing']))} |",
        f"| near topics: the book next door, shown as near, heading says so | {'/'.join(map(str, tally['near']))} |",
        f"| names: only that author's book | {'/'.join(map(str, tally['names']))} |",
        f"| plenty of matches: no near padding | {'/'.join(map(str, tally['unpadded']))} |",
        f"| unverified quotes shown | {unverified} |",
        "",
        f"Time to the decision: median {_median(decided)}. To the question: median {_median(asked_at)}.",
        f"Time to the first verified pick: median {_median(first_pick)}, slowest "
        f"{max(first_pick, default=0):.2f}s. Whole answer: median {_median(totals)}.",
        f"Cold first call (writes the shelf to the cache): {warm['seconds']['done']:.2f}s.",
        f"Calls: {calls}, ${spent:.4f} by the ledger (${spent / max(calls, 1):.5f} a call). Picks and choices "
        f"dropped by the checks: {rejected}. Failed calls: {failed}. Decisions the checks turned into nothing: "
        f"{emptied}. Questions that didn't hold and were answered instead: {unheld}.",
        "",
    ]
    return summary, lines


async def main(args: list[str]) -> None:
    use_ask = "--ask" in args
    only = []
    if "--only" in args:
        only = args[args.index("--only") + 1 :]
    books = catalog()
    report = [f"# Search eval, {len(CASES)} cases, {len(books)} sample books", ""]
    literal = {c["query"]: _literal(books, c["query"]) for c in CASES}
    started = time.monotonic()
    index = instant.Index(books)
    built = time.monotonic() - started
    started = time.monotonic()
    found = {c["query"]: _instant(index, c["query"]) for c in CASES}
    per_search = (time.monotonic() - started) / len(CASES)
    report += _table("Literal search (today)", score(literal))
    report += _table("Instant search", score(found))
    report += [
        f"Instant search: index built in {built * 1000:.0f} ms, {per_search * 1000:.1f} ms a search.",
        "",
    ]
    report += ["## Instant search, case by case", ""]
    for case in CASES:
        picks = found[case["query"]]
        mark = "ok" if (_found(case, picks, 3) if case["expect"] else not picks) else "MISS"
        mark = "(the Librarian's)" if case["kind"] == "near" else mark
        shown = "; ".join(f"{b} / {c}" for b, c in picks[:3]) or "(nothing)"
        report.append(f"- {mark} **{case['query']}** → {shown}")
    report.append("")
    if use_ask:
        print(f"Asking the Librarian ({ESTIMATE}).", flush=True)
        summary, lines = await run_ask(books, only)
        report += summary + lines
    folder = OUT_DIR / "search"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{datetime.now():%Y-%m-%d_%H%M%S}.md"
    path.write_text("\n".join(report), encoding="utf-8")
    shown = report[: report.index("## Instant search, case by case")]
    if use_ask:
        shown += report[report.index("## The Librarian") : report.index("## The Librarian, case by case")]
    print("\n".join(shown))
    print(f"Saved {path}")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
