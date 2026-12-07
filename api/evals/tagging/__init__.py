"""Catalogue evals: tag the sample shelf with the real prompt, score it against the hand-tagged gold set.

    uv run python -m evals.tagging                    # says what a run costs; spends nothing
    uv run python -m evals.tagging all                # every sample book, once (about $0.30)
    uv run python -m evals.tagging all --runs 3       # three runs, for stability (about $0.90)
    uv run python -m evals.tagging 0 5 17             # a few books, by their place on the sample shelf
    uv run python -m evals.tagging all --effort high --thinking

Targets (docs/design/tagging.md): precision at least 90% on each fixed facet, recall at least 75%,
evidence 100% verified, the same tags at least 90% of the time across runs. Precision counts a tag as right
when the gold set requires or allows it; recall counts only required tags. Output: evals/out/tagging/<time>.md.
"""

import asyncio
import itertools
import statistics
from datetime import UTC, datetime

from evals.run import OUT_DIR
from evals.usage import CountingClaude, on_model
from trove.ai.client import get_claude
from trove.books.samples import sample_documents
from trove.books.service import chapter_text
from trove.discovery import tagging
from trove.discovery.tagging import FIXED, Tagged, sentences, shelves

from .gold import BOOKS, GOLD, Gold

CONCURRENT_BOOKS = 4
COST_PER_BOOK = 0.015


def _gold_by_chapter(books: list[dict]) -> dict[str, Gold]:
    return {books[g.book]["chapters"][g.chapter - 1]["id"]: g for g in GOLD}


def _gold_tagged(books: list[dict]) -> dict[str, list[dict]]:
    """The gold set shaped like stored tags, required tags only, for its shelves."""
    by_book: dict[str, list[dict]] = {}
    for g in GOLD:
        chapter = {facet: [{"tag": tag} for tag in g.required[facet]] for facet in FIXED}
        by_book.setdefault(books[g.book]["_id"], []).append(chapter)
    return by_book


class Score:
    def __init__(self):
        self.kept = {facet: 0 for facet in FIXED}
        self.right = {facet: 0 for facet in FIXED}
        self.required = {facet: 0 for facet in FIXED}
        self.found = {facet: 0 for facet in FIXED}
        self.found_with_also = {facet: 0 for facet in FIXED}
        self.specifics_gold = self.specifics_found = self.specifics_kept = 0
        self.evidence_checked = self.evidence_bad = 0
        self.wrong: list[str] = []
        self.missed: list[str] = []

    def add(self, gold: Gold, chapter: dict, source: dict, label: str) -> None:
        numbered = sentences(chapter_text(source))
        for facet in FIXED:
            given = [t["tag"] for t in chapter.get(facet, [])]
            for item in chapter.get(facet, []):
                self.evidence_checked += 1
                if numbered[item["sentence"] - 1] != item["evidence"]:
                    self.evidence_bad += 1
            self.kept[facet] += len(given)
            for tag in given:
                if tag in gold.allowed(facet):
                    self.right[facet] += 1
                else:
                    self.wrong.append(f"{label} {facet}: {tag}")
            self.required[facet] += len(gold.required[facet])
            also = {a["tag"] for a in chapter.get("also", []) if a["facet"] == facet}
            for tag in gold.required[facet]:
                self.found_with_also[facet] += tag in given or tag in also
                if tag in given:
                    self.found[facet] += 1
                else:
                    self.missed.append(f"{label} {facet}: {tag}{' (in also)' if tag in also else ''}")
        kept = [tagging._fold(s["text"]) for s in chapter.get("specifics", [])]
        self.specifics_kept += len(kept)
        self.specifics_gold += len(gold.specifics)
        self.specifics_found += sum(
            any(tagging._fold(want) in have or have in tagging._fold(want) for have in kept)
            for want in gold.specifics
        )

    def precision(self, facet: str) -> float | None:
        return self.right[facet] / self.kept[facet] if self.kept[facet] else None

    def recall(self, facet: str) -> float | None:
        return self.found[facet] / self.required[facet] if self.required[facet] else None


def _percent(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.0%}"


def _stability(runs: list[dict[str, list[dict]]]) -> float | None:
    """Mean overlap (Jaccard) of each chapter's fixed tags between every pair of runs."""
    if len(runs) < 2:
        return None
    overlaps = []
    for first, second in itertools.combinations(runs, 2):
        for chapter_id in first.keys() & second.keys():
            a = {f"{f}:{t['tag']}" for f in FIXED for t in first[chapter_id].get(f, [])}
            b = {f"{f}:{t['tag']}" for f in FIXED for t in second[chapter_id].get(f, [])}
            overlaps.append(len(a & b) / len(a | b) if a | b else 1.0)
    return statistics.mean(overlaps) if overlaps else None


async def _tag_all(claude, books: list[dict]) -> list[Tagged]:
    limit = asyncio.Semaphore(CONCURRENT_BOOKS)

    async def one(book):
        async with limit:
            return await tagging.tag_book(claude, book)

    # The first call writes the cached vocabulary; the rest then read it at a tenth of the price.
    first = [await one(books[0])] if books else []
    return first + list(await asyncio.gather(*(one(book) for book in books[1:])))


def _shelf_lines(found: list[dict], titles: dict[str, str]) -> list[str]:
    lines = []
    for shelf in found:
        names = ", ".join(titles[b] for b in shelf["book_ids"]) or "none"
        lines.append(
            f"- **{shelf['name']}** ({len(shelf['book_ids'])}{'' if shelf['shown'] else ', hidden'}): {names}"
        )
    return lines


async def main(argv: list[str]) -> int:
    runs = int(argv[argv.index("--runs") + 1]) if "--runs" in argv else 1
    effort = argv[argv.index("--effort") + 1] if "--effort" in argv else None
    thinking = "--thinking" in argv
    words = [
        a
        for i, a in enumerate(argv)
        if not a.startswith("--") and (i == 0 or argv[i - 1] not in ("--runs", "--effort"))
    ]
    every = sample_documents(datetime.now(UTC))
    if not words:
        print(__doc__)
        print(f"A run of all {len(every)} books costs about ${COST_PER_BOOK * len(every):.2f}.")
        return 0
    chosen = every if words == ["all"] else [every[int(w)] for w in words]
    if effort or thinking:
        tagging.CALL_OPTIONS.update(
            {k: v for k, v in (("effort", effort), ("thinking", "adaptive" if thinking else None)) if v}
        )
    claude = CountingClaude(on_model(get_claude(), tagging.TAGGING_MODEL))
    gold = _gold_by_chapter(every)
    sources = {c["id"]: c for b in every for c in b["chapters"]}
    titles = {b["_id"]: b["title"] for b in every}

    all_runs, scores, failed, dropped = [], [], 0, {}
    for run in range(1, runs + 1):
        print(f"Run {run} of {runs}: {len(chosen)} books")
        results = await _tag_all(claude, chosen)
        score = Score()
        by_chapter, by_book = {}, {}
        for book, result in zip(chosen, results, strict=True):
            failed += result.failed
            for reason, count in result.dropped.reasons.items():
                dropped[reason] = dropped.get(reason, 0) + count
            by_book[book["_id"]] = result.chapters
            for number, chapter in enumerate(result.chapters, start=1):
                by_chapter[chapter["chapter_id"]] = chapter
                label = f"{BOOKS.index(book['title'])}.{number}"
                score.add(gold[chapter["chapter_id"]], chapter, sources[chapter["chapter_id"]], label)
        all_runs.append({"chapters": by_chapter, "books": by_book})
        scores.append(score)

    lines = [f"# Tagging eval, {datetime.now():%Y-%m-%d %H:%M}", ""]
    lines.append(f"{len(chosen)} books, {runs} run(s), {claude.line()}, failed calls {failed}")
    lines.append(f"Options: {tagging.CALL_OPTIONS}")
    lines += ["", "| facet | precision | recall | recall with also |", "|---|---|---|---|"]
    summary = []
    for facet in FIXED:
        kept = sum(s.kept[facet] for s in scores)
        right = sum(s.right[facet] for s in scores)
        required = sum(s.required[facet] for s in scores)
        found = sum(s.found[facet] for s in scores)
        with_also = sum(s.found_with_also[facet] for s in scores)
        p = right / kept if kept else None
        r = found / required if required else None
        r_also = with_also / required if required else None
        lines.append(
            f"| {facet} | {_percent(p)} ({right}/{kept}) | {_percent(r)} ({found}/{required}) | {_percent(r_also)} |"
        )
        summary.append(f"{facet} P {_percent(p)} R {_percent(r)} (with also {_percent(r_also)})")
    checked = sum(s.evidence_checked for s in scores)
    bad = sum(s.evidence_bad for s in scores)
    spec_found = sum(s.specifics_found for s in scores)
    spec_gold = sum(s.specifics_gold for s in scores)
    stability = _stability([r["chapters"] for r in all_runs])
    lines += [
        "",
        f"- Evidence verified: {checked - bad}/{checked}",
        f"- Specifics: found {spec_found}/{spec_gold} of the gold ones; kept {sum(s.specifics_kept for s in scores)}, "
        "all word for word (checked in code), no employers (dropped in code)",
        f"- Stability across runs: {_percent(stability)}",
        f"- Dropped by the checks: {dict(sorted(dropped.items())) or 'nothing'}",
    ]
    summary += [f"evidence {checked - bad}/{checked}", f"stability {_percent(stability)}", claude.line()]
    lines += ["", "## Shelves", "", "From the gold set (required tags):"]
    lines += _shelf_lines(shelves({k: v for k, v in _gold_tagged(every).items() if k in titles}), titles)
    lines += ["", "From run 1:"]
    lines += _shelf_lines(shelves(all_runs[0]["books"]), titles)
    for number, score in enumerate(scores, start=1):
        lines += ["", f"## Run {number}: not in gold", ""] + [f"- {w}" for w in score.wrong]
        lines += ["", f"## Run {number}: missed", ""] + [f"- {m}" for m in score.missed]
    lines += ["", "## Run 1, chapter by chapter", ""]
    for book in chosen:
        lines.append(f"### {book['title']}")
        for number, chapter in enumerate(all_runs[0]["books"][book["_id"]], start=1):
            g = gold[chapter["chapter_id"]]
            tags = "; ".join(
                f"{f}: " + ", ".join(f"{t['tag']} ({t['fit']}, {t['sentence']})" for t in chapter[f])
                for f in FIXED
            )
            lines.append(f"- **{number}.** {tags}")
            lines.append(f"  - needs: {' | '.join(n['text'] for n in chapter['needs'])}")
            lines.append(f"  - specifics: {', '.join(s['text'] for s in chapter['specifics']) or 'none'}")
            if chapter["proposed"]:
                lines.append(f"  - proposed: {chapter['proposed']}")
            if g.check:
                lines.append(f"  - gold check: {g.check}")
    path = OUT_DIR / "tagging" / f"{datetime.now():%Y-%m-%d_%H%M%S}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(summary))
    print(f"Saved {path}")
    return 0
