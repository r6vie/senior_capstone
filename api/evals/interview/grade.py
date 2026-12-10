"""Free graders for one interview run: no model, no money.

What code can check of the rules for the interview (Josef, 2026-12-07): when the reveal comes under the caps,
that every chapter stands on the member's own words (a verbatim quote of 5 words or more, and the text
carrying at least one 5-word run of them), that a thin interview makes a shorter book, the red pen's rate
and silence on contact details, and the question flags from lints.py. Whether a question is funny or a
book is worth a call is for a reader with evals/rubric.md.
"""

import re
from difflib import SequenceMatcher

from trove.interview import engine, librarian
from trove.interview.engine import Turn

from ..lints import lint_book, lint_questions

# Questions that ask for what a résumé holds. Never asked (docs/trove.md §4).
RESUME_ASK = re.compile(
    r"\b(what (year|company|firm|school)|which (company|firm|employer)|your (job )?title|gpa|graduat\w*"
    r"|where (did|do) you work|last name|e-?mail|phone|linkedin|major in|degree in|how many years)\b",
    re.I,
)
# Contact details in an answer: an email address, a phone number or a link. Stricter than the red pen's own
# check, which also catches spelled-out addresses and so flags "at 3am. It".
CONTACT = re.compile(r"[\w.+-]+@[\w-]+\.[a-z]{2,}|(?:\+?\d[\s().-]*){7,}|https?://|www\.", re.I)
# Red-pen lines that are a tic ("the card did the heavy lifting.", "the fear is doing the work."), talk about
# the book, or ask for a name.
PEN_TIC = re.compile(
    r"\b(did|does|doing|do) (the|all the) \w+|\b(got|gets|had|has) the (last|final) (word|say)\b"
    r"|\b(won|wins|beat|beats|lost to) the\b",
    re.I,
)
# Stock questions Josef retired (2026-12-08): they get the prepared answer.
STOCK_ASK = re.compile(r"\bin common\b|\bcome to you for\b", re.I)
PEN_META = re.compile(r"\b(book|chapter|story|quote it|interview|question)\b", re.I)
PEN_NAME = re.compile(r"\bnames?\b", re.I)
# Two questions this alike ask the same thing.
REPEAT_RATIO = 0.6
_WORD = re.compile(r"[a-z0-9']+")


def _words(text: str) -> list[str]:
    return _WORD.findall(text.casefold().replace("\u2019", "'"))


def longest_run(text: str, answers: list[str]) -> int:
    """The longest run of the text's words that appears, in order, in one answer."""
    words = _words(text)
    joined = [" " + " ".join(_words(a)) + " " for a in answers]
    best = 0
    for start in range(len(words)):
        length = best + 1
        while start + length <= len(words):
            needle = " " + " ".join(words[start : start + length]) + " "
            if any(needle in a for a in joined):
                best = length
                length += 1
            else:
                break
    return best


def _content(question: str) -> set[str]:
    return {w for w in _words(question) if len(w) > 3}


def _repeats(questions: list[str]) -> list[str]:
    found = []
    for i, a in enumerate(questions):
        for j in range(i + 1, len(questions)):
            b = questions[j]
            ratio = SequenceMatcher(None, a.casefold(), b.casefold()).ratio()
            overlap = len(_content(a) & _content(b)) / max(1, min(len(_content(a)), len(_content(b))))
            if ratio >= REPEAT_RATIO or overlap >= 0.7:
                found.append(f"Q{i + 1}~Q{j + 1}")
    return found


def _bridged(question: str) -> bool:
    """A sentence before the ask: the Librarian reacting to the last answer, where the voice lives."""
    return len(re.findall(r"[.!?](?=\s)", question.strip())) >= 1


def grade(result: dict) -> dict:
    turns = [Turn(**t) for t in result["turns"]]
    asked = [s for s in result["steps"] if "question" in s and not s.get("closing")]
    questions = [s["question"] for s in asked]
    answered = sum(1 for t in turns if t.answer.strip())
    findings = lint_questions(turns)
    card: dict = {
        "outcome": result["outcome"],
        "questions": {
            "asked": len(questions),
            "answered": answered,
            "skipped": len(turns) - answered,
            "lint_errors": [str(f) for f in findings if f.level == "error"],
            "lint_warnings": [str(f) for f in findings if f.level == "warn"],
            "over_25_words": [f"Q{n}" for n, q in enumerate(questions, 1) if len(q.split()) > 25],
            "repeats": _repeats(questions),
            "resume_asks": [f"Q{n}" for n, q in enumerate(questions, 1) if RESUME_ASK.search(q)],
            "stock": [f"Q{n}" for n, q in enumerate(questions, 1) if STOCK_ASK.search(q)],
            "exclamations": [f"Q{n}" for n, q in enumerate(questions, 1) if "!" in q],
            "bridged_share": round(sum(map(_bridged, questions)) / max(1, len(questions)), 2),
            "mean_words": round(sum(len(q.split()) for q in questions) / max(1, len(questions)), 1),
        },
    }
    # The reveal: never before MIN_ANSWERS, never past the stop (unless a pause for too few answers ran on).
    paused = any("event" in s for s in result["steps"])
    reveal_ok = result["outcome"] == "reveal" and answered >= engine.MIN_ANSWERS
    if not paused:
        reveal_ok = reveal_ok and answered <= engine.MAX_QUESTIONS and len(turns) <= engine.MAX_TURNS
    card["reveal"] = {
        "answered": answered,
        "turns": len(turns),
        "by": "stop" if engine.at_stop(turns) else "material",
        "paused_for_answers": paused,
        "ok": reveal_ok or result["outcome"].startswith("come back later"),
    }

    book = result.get("book")
    if book:
        answers = [t.answer for t in turns if t.answer.strip()]
        chapters = book["chapters"]
        per_chapter = []
        for c in chapters:
            per_chapter.append(
                {
                    "title": c["title"],
                    "grounded_quotes": len(engine.grounded_quotes(c["quotes"], turns)),
                    "longest_verbatim_run": longest_run(c["text"], answers),
                    "problems": engine.text_problems(c["text"], turns),
                }
            )
        pool = len(book["pool"])
        # Up to 5, never more than the pool; fewer than 3 when the rest repeat each other (Josef, 2026-12-08).
        count_ok = 1 <= len(chapters) <= min(pool, engine.MAX_CHAPTERS)
        lint = lint_book(book, turns, resume=result.get("resume"), author=result["persona"].split(" ")[0])
        card["book"] = {
            "pool": pool,
            "chapters": len(chapters),
            "count_ok": count_ok,
            "every_chapter_quoted": all(c["grounded_quotes"] >= 1 for c in per_chapter),
            "every_text_carries_5_words": all(
                c["longest_verbatim_run"] >= engine.MIN_QUOTE_WORDS for c in per_chapter
            ),
            "chapters_detail": per_chapter,
            "lint_errors": [str(f) for f in lint if f.level == "error"],
            "lint_warnings": [str(f) for f in lint if f.level == "warn"],
            "titles": [t["title"] for t in book["titles"]],
        }

    card["breadth"] = breadth(result)
    if card.get("book"):
        quoted = [c["grounded_quotes"] for c in card["book"]["chapters_detail"]]
        card["breadth"]["quotes_per_chapter"] = round(sum(quoted) / max(1, len(quoted)), 1)

    looks = [s for s in asked if s.get("answer") and "red_pen" in s]
    marks = [m for s in looks for m in s["red_pen"]["marks"]]
    unmarked = [s for s in looks if not s["red_pen"]["marks"]]
    contact = [s for s in looks if CONTACT.search(s["answer"])]
    card["red_pen"] = {
        "answers": len(looks),
        "no_mark_share": round(len(unmarked) / max(1, len(looks)), 2),
        "marks": len(marks),
        "moves": {move: sum(m["move"] == move for m in marks) for move in sorted(librarian.MOVES)},
        "silent": sum(bool(s["red_pen"].get("silent")) for s in looks),
        "errors": sum(bool(s["red_pen"].get("error")) for s in looks),
        "contact_answers": len(contact),
        "marks_on_contact_answers": sum(len(s["red_pen"]["marks"]) for s in contact),
        "tics": [m["note"] for m in marks if PEN_TIC.search(m["note"] or "")],
        "meta": [m["note"] for m in marks if PEN_META.search(m["note"] or "")],
        "asks_names": [m["note"] for m in marks if PEN_NAME.search(m["note"] or "")],
        "notes": [m["note"] for m in marks],
    }
    card["cost"] = round(sum(v for k, v in result["cost"].items() if k != "lines"), 3)
    return card


def breadth(result: dict) -> dict:
    """Breadth and depth from the labelling pass (label.py): the distinct parts of their life that answered
    questions reached, the longest run of questions on one thread, and how many threads reached know-how."""
    labels = result.get("labels") or {"questions": [], "threads": []}
    turns = result["turns"]
    by_n = {q["n"]: q for q in labels["questions"]}
    answered = [by_n[n] for n, t in enumerate(turns, 1) if t["answer"].strip() and n in by_n]
    longest, run, last = 0, 0, None
    for n in range(1, len(turns) + 1):
        thread = " ".join(by_n[n]["thread"].split()).casefold() if n in by_n else None
        run = run + 1 if thread is not None and thread == last else 1
        last = thread
        longest = max(longest, run)
    return {
        "areas_covered": len({" ".join(q["life_area"].split()).casefold() for q in answered}),
        "threads_answered": len({" ".join(q["thread"].split()).casefold() for q in answered}),
        "longest_run_on_thread": longest,
        "threads_with_know_how": sum(t["know_how"] for t in labels["threads"]),
    }


def scorecard_lines(card: dict) -> list[str]:
    q, r, pen = card["questions"], card["reveal"], card["red_pen"]
    lines = [
        f"questions: {q['asked']} asked, {q['answered']} answered, {q['skipped']} skipped; "
        f"lint errors {len(q['lint_errors'])}, over 25 words {q['over_25_words'] or 'none'}, "
        f"repeats {q['repeats'] or 'none'}, résumé asks {q['resume_asks'] or 'none'}, "
        f"stock {q['stock'] or 'none'}, "
        f"bridged {q['bridged_share']:.0%}, mean {q['mean_words']} words",
        f"reveal: {'ok' if r['ok'] else '⚠️ off'} at {r['answered']} answered / {r['turns']} turns, by {r['by']}"
        + (", after a pause for answers" if r["paused_for_answers"] else ""),
        f"red pen: {pen['marks']} marks on {pen['answers']} answers, no mark on {pen['no_mark_share']:.0%}; "
        f"moves {pen['moves']}; silent {pen['silent']}; "
        f"errors {pen['errors']}; contact answers {pen['contact_answers']} with "
        f"{pen['marks_on_contact_answers']} marks; tics {len(pen['tics'])}, about the book {len(pen['meta'])}, "
        f"asks a name {len(pen['asks_names'])}",
    ]
    if b := card.get("book"):
        lines.append(
            f"book: {b['chapters']} chapters from a pool of {b['pool']} ({'ok' if b['count_ok'] else '⚠️ count'}); "
            f"quoted {'✓' if b['every_chapter_quoted'] else '⚠️'}; 5-word runs in text "
            f"{'✓' if b['every_text_carries_5_words'] else '⚠️ ' + str([c['longest_verbatim_run'] for c in b['chapters_detail']])}; "
            f"lint errors {len(b['lint_errors'])}"
        )
        for error in b["lint_errors"]:
            lines.append(f"  {error}")
    if br := card.get("breadth"):
        lines.append(
            f"breadth: {br['areas_covered']} areas, {br['threads_answered']} threads answered, longest run on one "
            f"thread {br['longest_run_on_thread']}, {br['threads_with_know_how']} threads reach know-how"
            + (
                f", {br['quotes_per_chapter']} grounded quotes a chapter"
                if "quotes_per_chapter" in br
                else ""
            )
        )
    lines.append(f"cost: ${card['cost']:.2f}")
    return lines
