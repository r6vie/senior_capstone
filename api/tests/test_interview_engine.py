import json

import pytest

from tests.fakes import FakeClaude, text_message
from trove.ai.client import ClaudeRefused
from trove.ai.prompts import load_prompt
from trove.interview import engine
from trove.interview.engine import Draft, DraftChapter, TitleOption, Turn

ANSWERS = [
    "Honestly the texture was the whole problem. Every recipe online used guar gum and it felt slimy.",
    "I ferment the soy milk for eighteen hours, then strain it overnight, and that's what makes it thick.",
    "The first store said yes because I walked in with cold samples at four on a Friday.",
    "I do the business stuff on Sunday mornings and the lab gets everything else.",
]


def turns(count: int = 4, phase: str = "dig") -> list[Turn]:
    return [
        Turn(question=f"Question {n}?", answer=ANSWERS[n % len(ANSWERS)], phase=phase) for n in range(count)
    ]


def sent(claude: FakeClaude) -> str:
    content = claude.requests[-1]["messages"][0]["content"]
    return content if isinstance(content, str) else "".join(block["text"] for block in content)


def reply(data: dict):
    return text_message(json.dumps(data))


# Three threads, each with a moment and its own passage from ANSWERS, and a fourth candidate with its own:
# enough for a book.
GROUNDED = [
    {"thread": "texture", "has_moment": True, "missing": "", "quote": "Every recipe online used guar gum"},
    {
        "thread": "fermenting",
        "has_moment": True,
        "missing": "",
        "quote": "I ferment the soy milk for eighteen hours",
    },
    {
        "thread": "first store",
        "has_moment": True,
        "missing": "",
        "quote": "walked in with cold samples at four",
    },
    {
        "thread": "Sunday mornings",
        "has_moment": False,
        "missing": "a moment",
        "quote": "the business stuff on Sunday mornings",
    },
]


def plan(**overrides) -> dict:
    return {
        "threads": [{"thread": "texture without gums", "has_moment": True, "missing": "the exact steps"}],
        "breadth": [{"name": "the sourdough", "kind": "area", "note": "The texture, without gums."}],
        "area": "the sourdough",
        "phase": "dig",
        "question": "What did the first batch that worked look like?",
        "topic": "the batch that finally worked",
        "ready_for_reveal": False,
    } | overrides


def chapter(quote: str, title: str = "Thick without gums") -> dict:
    return {"title": title, "text": "How to get texture from fermentation alone.", "quotes": [quote]}


TITLES = [{"title": f"Title {n}", "why": "You kept coming back to it."} for n in range(3)]
BLURB = "I make sourdough thick with nothing but time. I learned it the slow way, one split batch at a time."


async def test_next_turn_sends_the_transcript_with_structured_output_and_adaptive_thinking():
    claude = FakeClaude([reply(plan())])
    result = await engine.next_turn(claude, turns=turns(3), resume_text="Chemical engineering, BS 2018")

    assert result.question == "What did the first batch that worked look like?"
    assert result.topic == "the batch that finally worked"
    request = claude.requests[0]
    assert request["model"] == "claude-opus-5-5"
    assert request["thinking"] == {"type": "adaptive"}
    assert request["output_config"]["format"]["type"] == "json_schema"
    assert "Librarian" in request["system"]
    blocks = request["messages"][0]["content"]
    assert blocks[0]["text"] == "<resume>\nChemical engineering, BS 2018\n</resume>\n"
    assert f"A1: {ANSWERS[0]}" in blocks[2]["text"]
    # The breakpoint sits on the newest turn, not on the status line that changes every request.
    assert [i for i, b in enumerate(blocks) if "cache_control" in b] == [len(blocks) - 2]


async def test_the_first_question_is_always_sweep_and_has_no_resume_block_without_a_resume():
    claude = FakeClaude([reply(plan(phase="dig"))])
    result = await engine.next_turn(claude, turns=[], resume_text=None)
    assert result.phase == "sweep"
    assert "<resume>" not in sent(claude)


async def test_the_reveal_is_never_offered_too_early():
    claude = FakeClaude([reply(plan(phase="shape", ready_for_reveal=True)), reply(plan())])
    result = await engine.next_turn(claude, turns=turns(engine.MIN_ANSWERS - 1), resume_text=None)
    assert result.ready_for_reveal is False


async def test_skipped_answers_dont_count_toward_the_reveal():
    skipped = [Turn(question="Q?", answer="  ", phase="sweep") for _ in range(engine.MIN_ANSWERS)]
    claude = FakeClaude([reply(plan(ready_for_reveal=True)), reply(plan())])
    result = await engine.next_turn(claude, turns=skipped, resume_text=None)
    assert result.ready_for_reveal is False
    assert "(skipped)" in sent(claude)


async def test_the_reveal_is_forced_at_the_question_limit():
    claude = FakeClaude([reply(plan(phase="shape", ready_for_reveal=False, threads=GROUNDED))])
    result = await engine.next_turn(
        claude,
        turns=turns(engine.MAX_QUESTIONS),
        resume_text=None,
        threads=[engine.Thread.model_validate(t) for t in GROUNDED],
    )
    assert result.ready_for_reveal is True
    assert "That is the limit" in sent(claude)


async def test_at_the_hard_stop_thin_material_still_closes_in_one_call():
    # A hard stop at 12 (Josef, 2026-12-07): the book is written from what's there, a shorter one if need be.
    claude = FakeClaude([reply(plan(phase="dig", question="Thank you. I have what I need."))])
    result = await engine.next_turn(claude, turns=turns(engine.MAX_QUESTIONS), resume_text=None)
    assert result.ready_for_reveal is True
    assert "That is the limit" in sent(claude)
    assert len(claude.requests) == 1


async def test_no_number_and_no_push_reach_the_interviewer_until_the_last_question():
    # Josef, 2026-12-09: the Librarian calls the book on its own judgment, so the status never names the floor, the
    # ceiling or a target, and never says to wrap up or keep going. The ceiling is a plain fact on the last question.
    for count in range(1, engine.MAX_QUESTIONS - 1):
        claude = FakeClaude([reply(plan())])
        await engine.next_turn(claude, turns=turns(count), resume_text=None)
        status = sent(claude).split("</interview>")[1]
        assert "last question" not in status and "limit" not in status
        for push in ("Wrap up", "too early", "don't close", "close only", str(engine.MAX_QUESTIONS)):
            assert push not in status
    claude = FakeClaude([reply(plan())])
    await engine.next_turn(claude, turns=turns(engine.MAX_QUESTIONS - 1), resume_text=None)
    assert "This is the last question you can ask." in sent(claude)
    assert "That is the limit" not in sent(claude)
    prompt = load_prompt("interview/interviewer")
    for anchor in (
        "8\u201312",
        "8\u201310",
        "12 at most",
        "can't end the interview themselves",
        "close only when",
    ):
        assert anchor not in prompt


async def test_a_close_below_the_floor_is_asked_again_without_the_floor():
    claude = FakeClaude(
        [
            reply(plan(question="That's a book. I'm calling it.", ready_for_reveal=True, threads=GROUNDED)),
            reply(plan(question="What happened the week the batch split?")),
        ]
    )
    result = await engine.next_turn(claude, turns=turns(engine.MIN_ANSWERS - 1), resume_text=None)
    assert (result.ready_for_reveal, result.question) == (False, "What happened the week the batch split?")
    assert "The interview can't end yet." in sent(claude) and str(engine.MIN_ANSWERS) not in sent(
        claude
    ).split("</interview>")[1].replace("Questions asked so far: 3. Answered: 3.", "")


async def test_past_the_turn_limit_with_too_few_answers_it_asks_on():
    skip = Turn(question="Q?", answer="", phase="dig")
    history = [*turns(engine.MIN_ANSWERS - 1), *[skip] * (engine.MAX_TURNS + 2 - engine.MIN_ANSWERS)]
    claude = FakeClaude([reply(plan(ready_for_reveal=True, threads=GROUNDED)), reply(plan())])
    result = await engine.next_turn(claude, turns=history, resume_text=None)
    assert result.ready_for_reveal is False
    assert "The interview can't end yet." in sent(claude)
    assert "That is the limit" not in sent(claude)


async def test_a_close_on_thin_threads_is_asked_again_for_a_question():
    claude = FakeClaude(
        [
            reply(plan(phase="shape", question="Thanks, I have enough.", ready_for_reveal=True)),
            reply(plan(question="What happened the week the batch split?", ready_for_reveal=True)),
        ]
    )
    result = await engine.next_turn(claude, turns=turns(engine.MIN_ANSWERS + 2), resume_text=None)
    assert (result.ready_for_reveal, result.question) == (False, "What happened the week the batch split?")
    assert len(claude.requests) == 2
    # Facts, not a nudge: what the code found missing.
    assert "Not a book yet" in sent(claude) and "texture without gums: no quote yet" in sent(claude)


async def test_a_close_on_grounded_threads_ends_the_interview_in_one_call():
    claude = FakeClaude([reply(plan(phase="shape", ready_for_reveal=True, threads=GROUNDED))])
    result = await engine.next_turn(claude, turns=turns(engine.MIN_ANSWERS + 2), resume_text=None)
    assert result.ready_for_reveal is True
    assert len(claude.requests) == 1


def test_the_material_holds_only_on_three_moments_each_on_its_own_checked_passage():
    def threads(*changes: dict) -> list[engine.Thread]:
        return [engine.Thread.model_validate(t | c) for t, c in zip(GROUNDED, changes, strict=True)]

    history = turns(4)
    assert engine.material_holds(threads({}, {}, {}, {}), history)
    # Three solid chapters alone aren't enough: no room to choose (Josef, 2026-12-09).
    assert not engine.material_holds(threads({}, {}, {}, {"quote": ""}), history)
    # A fourth with a moment makes up for a third without one.
    assert engine.material_holds(threads({}, {}, {"has_moment": False}, {"has_moment": True}), history)
    # A thread without a moment, an invented quote, or a passage another thread already stands on.
    assert not engine.material_holds(threads({}, {"has_moment": False}, {}, {}), history)
    assert not engine.material_holds(
        threads({}, {}, {"quote": "I sold ten thousand jars in a week"}, {}), history
    )
    assert not engine.material_holds(threads({}, {}, {"quote": GROUNDED[0]["quote"]}, {}), history)
    # Too short to show the thread is theirs.
    assert not engine.material_holds(threads({}, {}, {"quote": "cold samples"}, {}), history)


def test_the_threads_come_back_with_what_the_quote_check_finds():
    # So the interviewer's sense of its grounded material can't drift from material_holds (Josef, 2026-12-09).
    threads = [
        engine.Thread.model_validate(t)
        for t in [
            *GROUNDED[:2],
            GROUNDED[3],
            {
                "thread": "invented",
                "has_moment": True,
                "missing": "",
                "quote": "I sold ten thousand jars in a week",
            },
            {"thread": "twin", "has_moment": True, "missing": "", "quote": GROUNDED[0]["quote"]},
            {"thread": "short", "has_moment": True, "missing": "", "quote": "cold samples"},
            {"thread": "unquoted", "has_moment": False, "missing": "everything"},
        ]
    ]
    block = engine._threads_block(threads, turns(4))
    assert "Grounded, with a moment: texture, fermenting." in block
    assert "Grounded, no moment yet: Sunday mornings." in block
    assert "invented (its quote isn't word for word in one of their answers)" in block
    assert "twin (its quote is another thread's)" in block
    assert "short (its quote is too short)" in block and "unquoted (no quote yet)" in block
    assert not engine.material_holds(threads, turns(4))


async def test_shape_never_plays_anything_back():
    # Josef's call: the member knows what they said, so Shape never asks them to confirm it.
    claude = FakeClaude([reply(plan(phase="shape", playback="You make sourdough."))])
    result = await engine.next_turn(claude, turns=turns(), resume_text=None)
    assert result.phase == "shape"
    assert "playback" not in result.model_dump()
    assert "playback" not in engine.TurnPlan.model_json_schema()["properties"]


async def test_refusals_propagate():
    claude = FakeClaude([text_message("", stop_reason="refusal")])
    with pytest.raises(ClaudeRefused):
        await engine.next_turn(claude, turns=turns(), resume_text=None)


async def test_draft_keeps_only_verbatim_quotes_and_assigns_ids():
    pool = [
        chapter("used guar gum and it felt slimy", "Why gums feel wrong"),
        # Curly apostrophe and extra spacing still match the member's words.
        chapter("strain it overnight,  and that\u2019s what makes it thick", "Eighteen hours"),
        chapter("walked in with cold samples", "The Friday sample"),
        chapter("I invented this sentence", "Made up"),
    ]
    claude = FakeClaude([reply({"pool": pool, "titles": TITLES, "blurb": BLURB})])
    draft = await engine.draft_book(claude, turns=turns())

    assert [c.title for c in draft.pool] == ["Why gums feel wrong", "Eighteen hours", "The Friday sample"]
    assert len({c.id for c in draft.pool}) == 3
    assert draft.titles == []
    assert draft.blurb == BLURB
    assert "titles" not in load_prompt("interview/draft").split("## Output")[1]


def material(*quotes: str) -> list[dict]:
    return [{"conversation": f"Thread {n}", "quote": quote} for n, quote in enumerate(quotes)]


async def test_titles_come_from_their_own_quick_call():
    claude = FakeClaude(
        [
            reply(
                {
                    "material": material(
                        "used guar gum and it felt slimy",
                        "strain it overnight, and that's what makes it thick",
                        "walked in with cold samples",
                    ),
                    "titles": TITLES,
                }
            )
        ]
    )
    titles = await engine.write_titles(claude, turns=turns())
    assert [t.title for t in titles] == [t["title"] for t in TITLES]
    request = claude.requests[0]
    assert request["model"] == "claude-opus-5-5"
    assert request["output_config"]["effort"] == engine.TITLE_EFFORT == "medium"


async def test_too_little_material_stops_before_any_title():
    # The gate: the model itself finds only two conversations, so asking again can't help.
    two = reply(
        {
            "material": material("used guar gum and it felt slimy", "walked in with cold samples"),
            "titles": TITLES,
        }
    )
    claude = FakeClaude([two])
    with pytest.raises(engine.NotEnoughMaterial):
        await engine.write_titles(claude, turns=turns())
    assert len(claude.requests) == 1

    # Three listed, but one passage isn't theirs and another repeats: one retry, then too little.
    bad = reply(
        {
            "material": material(
                "used guar gum and it felt slimy",
                "used guar gum and it felt slimy",
                "I invented this sentence",
            ),
            "titles": TITLES,
        }
    )
    claude = FakeClaude([bad, bad])
    with pytest.raises(engine.NotEnoughMaterial):
        await engine.write_titles(claude, turns=turns())
    assert len(claude.requests) == 2


async def test_a_first_book_gets_titles_for_a_shorter_book_after_one_retry():
    two = reply(
        {
            "material": material("used guar gum and it felt slimy", "walked in with cold samples"),
            "titles": TITLES,
        }
    )
    # The model itself found two: no retry, and the titles read what's there.
    claude = FakeClaude([two])
    titles = await engine.write_titles(claude, turns=turns(), min_chapters=engine.MIN_SHORT_CHAPTERS)
    assert len(titles) == 3 and len(claude.requests) == 1

    # Three listed but only one grounded: asked once more, then a shorter book.
    one = reply(
        {
            "material": material("used guar gum and it felt slimy", "I invented this", "nor this one either"),
            "titles": TITLES,
        }
    )
    claude = FakeClaude([one, one])
    titles = await engine.write_titles(claude, turns=turns(), min_chapters=engine.MIN_SHORT_CHAPTERS)
    assert len(titles) == 3 and len(claude.requests) == 2

    # Nothing of theirs at all is still refused.
    none = reply({"material": material("I invented this sentence"), "titles": TITLES})
    with pytest.raises(engine.NotEnoughMaterial):
        await engine.write_titles(FakeClaude([none]), turns=turns(), min_chapters=engine.MIN_SHORT_CHAPTERS)


async def test_a_first_books_pool_of_two_is_kept_after_one_retry():
    two = reply({"pool": [chapter(ANSWERS[0][:40]), chapter(ANSWERS[1][:40], "Overnight")], "blurb": BLURB})
    claude = FakeClaude([two, two])
    draft = await engine.draft_book(claude, turns=turns(), min_chapters=engine.MIN_SHORT_CHAPTERS)
    assert [c.title for c in draft.pool] == ["Thick without gums", "Overnight"]
    assert len(claude.requests) == 2
    # Every chapter still stands on a real quote.
    assert all(c.quotes for c in draft.pool)
    with pytest.raises(engine.NotEnoughMaterial):
        await engine.draft_book(FakeClaude([two, two]), turns=turns())


async def test_a_shorter_book_keeps_the_chapters_picked_from_its_pool():
    short = a_draft().model_copy(update={"pool": a_draft().pool[:2]})
    picked = [
        {"pool_id": "c1", "title": "Second first", "text": "Angled."},
        {"pool_id": "c0", "title": "Then this", "text": "Angled."},
    ]
    claude = FakeClaude([reply({"chapters": picked, "blurb": BLURB})])
    finished = await engine.finish_book(claude, turns=turns(), draft=short)
    assert [c.id for c in finished.chapters] == ["c1", "c0"]


async def test_draft_retries_once_when_too_little_is_grounded_then_gives_up():
    ungrounded = reply({"pool": [chapter("not something they said")], "titles": TITLES, "blurb": BLURB})
    claude = FakeClaude([ungrounded, ungrounded])
    with pytest.raises(ValueError):
        await engine.draft_book(claude, turns=turns())
    assert len(claude.requests) == 2


async def test_draft_retries_when_the_blurb_is_too_long():
    pool = [chapter(ANSWERS[n][:40]) for n in range(3)]
    too_long = reply({"pool": pool, "titles": TITLES, "blurb": "I " + "know " * 200})
    claude = FakeClaude([too_long, reply({"pool": pool, "titles": TITLES, "blurb": f"  {BLURB} "})])
    draft = await engine.draft_book(claude, turns=turns())
    assert draft.blurb == BLURB
    assert len(claude.requests) == 2


def a_draft() -> Draft:
    return Draft(
        pool=[DraftChapter(id=f"c{n}", title=f"Pool {n}", text="S.", quotes=[ANSWERS[n]]) for n in range(4)],
        titles=[TitleOption(**t) for t in TITLES],
        blurb="I know the pool.",
    )


async def test_finish_uses_pool_ids_and_quotes_and_ignores_unknown_or_repeated_ids():
    picked = [
        {"pool_id": "c2", "title": "First", "text": "Angled."},
        {"pool_id": "nope", "title": "Ghost", "text": "?"},
        {"pool_id": "c0", "title": "Second", "text": "Angled."},
        {"pool_id": "c2", "title": "Again", "text": "?"},
        {"pool_id": "c1", "title": "Third", "text": "Angled."},
    ]
    claude = FakeClaude([reply({"chapters": picked, "blurb": BLURB})])
    finished = await engine.finish_book(claude, turns=turns(), draft=a_draft())
    chapters = finished.chapters

    assert [(c.id, c.title) for c in chapters] == [("c2", "First"), ("c0", "Second"), ("c1", "Third")]
    assert chapters[0].quotes == [ANSWERS[2]]
    # One inside for all three titles: it's written knowing all of them, and none is chosen.
    sent_text = claude.requests[0]["messages"][0]["content"]
    assert "<titles>\n" + "\n".join(f"- {t['title']}" for t in TITLES) + "\n</titles>" in sent_text
    assert "chosen_title" not in sent_text
    assert finished.blurb == BLURB


async def test_a_short_pick_stands_and_only_a_garbled_one_falls_back_to_the_pool():
    # Chapters left out for repeating another stay out: two chapters is a whole book (Josef, 2026-12-08).
    picked = [
        {"pool_id": "c3", "title": "Only", "text": "S."},
        {"pool_id": "c1", "title": "Two", "text": "S."},
    ]
    claude = FakeClaude([reply({"chapters": picked, "blurb": ""})])
    finished = await engine.finish_book(claude, turns=turns(), draft=a_draft())
    assert [c.id for c in finished.chapters] == ["c3", "c1"]
    # An unusable blurb falls back to the draft's.
    assert finished.blurb == "I know the pool."

    garbled = [{"pool_id": "nope", "title": "Ghost", "text": "?"}]
    claude = FakeClaude([reply({"chapters": garbled, "blurb": BLURB})])
    finished = await engine.finish_book(claude, turns=turns(), draft=a_draft())
    assert [c.id for c in finished.chapters] == ["c0", "c1", "c2"]


async def test_no_chapter_keeps_any_of_the_three_titles():
    # Quality's real run: the book and its chapter 1 were both "Almost nothing is really lost". Any of the
    # three may go on the cover, so a chapter may echo none of them.
    title = "Almost nothing is really lost"
    draft = a_draft()
    draft.titles[2] = TitleOption(title=title, why="The thread.")
    echo = [{"pool_id": "c0", "title": "Almost nothing is really lost.", "text": "S."}]
    rest = [{"pool_id": f"c{n}", "title": f"T{n}", "text": "S."} for n in (1, 2)]
    fixed = [{"pool_id": "c0", "title": "The bin under the bench", "text": "S."}]
    claude = FakeClaude(
        [reply({"chapters": echo + rest, "blurb": BLURB}), reply({"chapters": fixed + rest, "blurb": BLURB})]
    )
    finished = await engine.finish_book(claude, turns=turns(), draft=draft)
    assert [c.title for c in finished.chapters] == ["The bin under the bench", "T1", "T2"]
    assert "No chapter may be titled the same as any of the three titles" in sent(claude)

    # Echoed twice over: the chapter falls back to its pool title.
    claude = FakeClaude([reply({"chapters": echo + rest, "blurb": BLURB})] * 2)
    finished = await engine.finish_book(claude, turns=turns(), draft=draft)
    assert finished.chapters[0].title == "Pool 0"


def test_a_title_inside_another_is_an_echo():
    assert engine._echoes_title("Why almost nothing is really lost", "Almost nothing is really lost")
    assert engine._echoes_title("The fryer only cooks", "the fryer only cooks!")
    assert not engine._echoes_title("The fryer line", "The fryer only cooks")
    assert not engine._echoes_title("The line", "Stuck with the line")


async def test_write_blurb_sees_only_the_chapters_left_and_retries_once():
    book = a_draft().pool[:3]
    claude = FakeClaude([reply({"blurb": "x" * 601}), reply({"blurb": BLURB})])
    assert await engine.write_blurb(claude, turns=turns(), chapters=book) == BLURB
    assert "Pool 2" in sent(claude) and "Pool 3" not in sent(claude)
    assert claude.requests[0]["system"] == load_prompt("interview/blurb")

    claude = FakeClaude([reply({"blurb": " "}), reply({"blurb": "I " + "know " * 200 + "a lot."})])
    with pytest.raises(ValueError):
        await engine.write_blurb(claude, turns=turns(), chapters=book)


def test_prompts_state_the_grounding_rule():
    for name in ("draft", "finish", "blurb"):
        assert "Grounding" in load_prompt(f"interview/{name}")


def test_a_long_blurb_is_cut_back_to_whole_sentences():
    sentence = "I learned this one the slow way. "
    assert engine._usable_blurb(sentence * 30) == (sentence * 18).strip()
    assert len((sentence * 18).strip()) <= engine.MAX_BLURB
    assert engine._usable_blurb("I " + "know " * 200 + ". Short.") is None


# When answers run thin (docs/trove.md §4, §9.9).


async def test_the_question_call_carries_its_own_threads_forward():
    # No notebook beside it (Josef, 2026-12-07): the last ranking comes back, after the cached transcript.
    claude = FakeClaude([reply(plan())])
    first = await engine.next_turn(claude, turns=turns(2), resume_text=None)
    assert first.threads == [
        engine.Thread(thread="texture without gums", has_moment=True, missing="the exact steps")
    ]
    assert "<your_threads>" not in sent(claude)
    claude = FakeClaude([reply(plan())])
    await engine.next_turn(claude, turns=turns(3), resume_text=None, threads=first.threads)
    assert "- texture without gums (has a moment): the exact steps" in sent(claude)
    blocks = claude.requests[-1]["messages"][0]["content"]
    assert "cache_control" not in blocks[-1] and "<your_threads>" in blocks[-1]["text"]
    assert "<notebook>" not in sent(claude) and "builds_on" not in load_prompt("interview/interviewer")


def answered(*answers: str, phase: str = "dig") -> list[Turn]:
    return [Turn(question=f"Question {n}?", answer=a, phase=phase) for n, a in enumerate(answers)]


async def test_thin_answers_ask_for_a_sharper_angle_but_a_long_unsure_story_does_not():
    claude = FakeClaude([reply(plan())])
    await engine.next_turn(
        claude, turns=answered(ANSWERS[0], "Not really.", "Math, I guess."), resume_text=None
    )
    assert "Answers are running thin" in sent(claude)

    story = "I don't know, I guess it started when the printers broke and nobody would touch them, so I watched videos."
    claude = FakeClaude([reply(plan())])
    await engine.next_turn(claude, turns=answered(story, ANSWERS[1], "Fine."), resume_text=None)
    assert "Answers are running thin" not in sent(claude)


async def test_a_skip_moves_to_other_ground_and_isnt_counted_or_thin():
    skip = Turn(question="What do people get wrong?", answer="", phase="dig")
    claude = FakeClaude([reply(plan())])
    await engine.next_turn(claude, turns=[*turns(4), skip], resume_text=None)
    assert "A5: (skipped)" in sent(claude)
    assert "Move to other ground: don't rephrase it" in sent(claude)
    assert "Questions asked so far: 4." in sent(claude)
    # Skips say "not this", not "I'm unsure", so they never make answers look thin.
    claude = FakeClaude([reply(plan())])
    await engine.next_turn(
        claude,
        turns=[*turns(2), skip, skip, Turn(question="Q?", answer=ANSWERS[2], phase="dig")],
        resume_text=None,
    )
    assert "running thin" not in sent(claude)

    claude = FakeClaude([reply(plan())])
    history = [*turns(engine.MAX_QUESTIONS - 1), *[skip] * (engine.MAX_TURNS - engine.MAX_QUESTIONS)]
    assert (await engine.next_turn(claude, turns=history, resume_text=None)).ready_for_reveal is False

    claude = FakeClaude([reply(plan(threads=GROUNDED))])
    history = [*turns(10), *[skip] * (engine.MAX_TURNS - 10)]
    assert (await engine.next_turn(claude, turns=history, resume_text=None)).ready_for_reveal is True


async def test_the_map_comes_back_with_the_questions_counted_in_code():
    # The generalist interviewer (Josef, 2026-12-09): no phase forcing, but its own map of the member comes back
    # each turn with how many questions each entry has had, counted from the turns, never from the model.
    claude = FakeClaude([reply(plan())])
    first = await engine.next_turn(claude, turns=turns(1), resume_text=None)
    assert first.area == "the sourdough" and first.breadth[0].name == "the sourdough"
    assert "<your_map>" not in sent(claude)

    on = [
        Turn(question=f"Q{n}?", answer=ANSWERS[n % 2], phase="dig", area="The sourdough ") for n in range(3)
    ]
    skipped = Turn(question="Q?", answer="", phase="dig", area="the sourdough")
    breadth = [
        *first.breadth,
        engine.MapEntry(name="the night shift", kind="area", note="Named once, never asked."),
    ]
    claude = FakeClaude([reply(plan())])
    await engine.next_turn(
        claude,
        turns=[Turn(question="Q0?", answer=ANSWERS[0], phase="sweep", area="the farm"), *on, skipped],
        resume_text=None,
        breadth=breadth,
    )
    text = sent(claude)
    assert "- the sourdough (area): 4 questions, 3 answered. The texture, without gums." in text
    assert "- the night shift (area): no questions yet. Named once, never asked." in text
    assert "- the farm: 1 question. No longer on your map." in text
    assert "The last 4 questions in a row were on the sourdough." in text
    # Nothing tells it to stay wide or wrap up: it decides.
    assert "Stay in Sweep" not in text and "Wrap up" not in text


def test_the_interviewer_bans_small_talk_and_reassurance():
    prompt = load_prompt("interview/interviewer")
    assert "no small talk, no reassurance" in prompt
    assert "**Reframe.**" in prompt and "**Widen.**" in prompt


async def test_one_quote_grounds_only_one_chapter():
    answers = turns(engine.MAX_QUESTIONS)
    quote = answers[0].answer
    thin = [chapter(quote), chapter(quote, "Another"), chapter(quote, "A third")]
    claude = FakeClaude(
        [
            reply({"pool": thin, "titles": TITLES, "blurb": BLURB}),
            reply({"pool": thin, "titles": TITLES, "blurb": BLURB}),
        ]
    )
    with pytest.raises(engine.NotEnoughMaterial):
        await engine.draft_book(claude, turns=answers)


async def test_more_material_asks_on_and_holds_the_close_even_at_the_stop():
    claude = FakeClaude([reply(plan(ready_for_reveal=True, phase="shape")), reply(plan())])
    result = await engine.next_turn(
        claude, turns=turns(engine.MAX_QUESTIONS - 1), resume_text=None, more_material=True
    )
    assert result.ready_for_reveal is False
    assert result.phase == "dig"
    assert "can't yet make three distinct chapters" in sent(claude)

    # Held even at the stop: nothing yet can ground a chapter ("Come back and add", Josef 2026-12-07).
    claude = FakeClaude([reply(plan(ready_for_reveal=True, phase="dig", threads=GROUNDED)), reply(plan())])
    result = await engine.next_turn(
        claude, turns=turns(engine.MAX_QUESTIONS), resume_text=None, more_material=True
    )
    assert result.ready_for_reveal is False
    assert "in their words" in sent(claude)


def test_an_answer_is_quotable_from_five_words():
    assert not engine.quotable([Turn(question="Q?", answer="Not much, honestly.", phase="dig")])
    assert engine.quotable([Turn(question="Q?", answer="I fixed it by hand twice.", phase="dig")])


def test_a_quote_needs_five_words():
    said = [engine.Turn(question="Q?", answer="I made it. I made it work on the third try.", phase="dig")]
    assert engine.grounded_quotes(["I made it."], said) == []
    assert engine.grounded_quotes(["I made it work on"], said) == ["I made it work on"]


async def test_a_pool_chapter_with_a_resume_only_term_is_dropped_without_asking_again():
    said = [engine.Turn(question="Q?", answer=a, phase="dig") for a in ANSWERS]
    leak = {"title": "My time at Brindle", "text": "It was at Brindle.", "quotes": [ANSWERS[0]]}
    clean = [chapter(answer, f"Clean {n}") for n, answer in enumerate(ANSWERS[:3])]
    claude = FakeClaude([reply({"pool": [leak, *clean], "blurb": BLURB})])
    draft = await engine.draft_book(claude, turns=said, leaks=lambda text: "Brindle" in text)
    assert len(claude.requests) == 1
    assert [c.title for c in draft.pool] == ["Clean 0", "Clean 1", "Clean 2"]


async def test_a_pool_chapter_that_talks_about_itself_is_dropped_and_the_call_asked_again_only_if_thin():
    said = [engine.Turn(question="Q?", answer=a, phase="dig") for a in ANSWERS]

    def framed(answer, title):
        return {"title": title, "text": "This chapter is about texture.", "quotes": [answer]}

    clean = [chapter(answer, f"Clean {n}") for n, answer in enumerate(ANSWERS[:3])]
    claude = FakeClaude([reply({"pool": [framed(ANSWERS[3], "Framed"), *clean], "blurb": BLURB})])
    draft = await engine.draft_book(claude, turns=said)
    assert len(claude.requests) == 1
    assert [c.title for c in draft.pool] == ["Clean 0", "Clean 1", "Clean 2"]
    # Two of four survive: that is too few, so the call is asked once more.
    thin = [framed(ANSWERS[0], "F0"), framed(ANSWERS[1], "F1"), *clean[2:], chapter(ANSWERS[3], "Clean 3")]
    claude = FakeClaude([reply({"pool": thin, "blurb": BLURB}), reply({"pool": clean, "blurb": BLURB})])
    draft = await engine.draft_book(claude, turns=said)
    assert len(claude.requests) == 2
    assert [c.title for c in draft.pool] == ["Clean 0", "Clean 1", "Clean 2"]


def test_a_call_the_member_mentioned_is_not_framing():
    said = [engine.Turn(question="Q?", answer="Then I got a call from the plant manager.", phase="dig")]
    assert engine.text_problems("I got a call from the plant manager.", said) == []
    assert engine.text_problems("This chapter covers the plant.", said)


async def test_a_blurb_with_a_resume_only_term_is_never_returned():
    claude = FakeClaude([reply({"blurb": "At Brindle, I did it."}), reply({"blurb": "I did it, twice."})])
    blurb = await engine.write_blurb(
        claude, turns=turns(1), chapters=[], leaks=lambda text: "Brindle" in text
    )
    assert blurb == "I did it, twice."


async def test_the_turn_limit_never_goes_below_the_floor():
    skipped = [engine.Turn(question=f"Q{n}?", answer="", phase="dig") for n in range(engine.MAX_TURNS - 1)]
    said = [*skipped, engine.Turn(question="Q?", answer="Not sure.", phase="dig")]
    claude = FakeClaude([reply(plan(ready_for_reveal=True)), reply(plan())])
    result = await engine.next_turn(claude, turns=said, resume_text=None)
    assert result.ready_for_reveal is False


async def test_revise_wont_ground_two_changes_on_one_quote():
    said = [
        engine.Turn(question="Old?", answer=ANSWERS[0], phase="dig"),
        engine.Turn(question="New?", answer=ANSWERS[1], phase="adding"),
    ]
    change = {
        "kind": "new",
        "chapter_id": None,
        "title": "First",
        "text": "S.",
        "quotes": [ANSWERS[1]],
        "note": "N.",
    }
    claude = FakeClaude([reply({"changes": [change, {**change, "title": "Second"}], "blurb": BLURB})])
    revision = await engine.revise_book(claude, turns=said, round_start=1, chapters=[], blurb=None)
    assert [c.title for c in revision.changes] == ["First"]


async def test_revise_drops_a_change_with_a_resume_only_term():
    said = [
        engine.Turn(question="Old?", answer=ANSWERS[0], phase="dig"),
        engine.Turn(question="New?", answer=ANSWERS[1], phase="adding"),
    ]
    change = {
        "kind": "new",
        "chapter_id": None,
        "title": "My time at Brindle",
        "text": "S.",
        "quotes": [ANSWERS[1]],
        "note": "N.",
    }
    claude = FakeClaude(
        [reply({"changes": [change], "blurb": BLURB}), reply({"changes": [change], "blurb": BLURB})]
    )
    revision = await engine.revise_book(
        claude, turns=said, round_start=1, chapters=[], blurb=None, leaks=lambda text: "Brindle" in text
    )
    assert revision.changes == []
    assert revision.dropped_for_names is False
    assert len(claude.requests) == 2


async def test_revise_retries_a_leak_once_and_can_recover():
    said = [
        engine.Turn(question="Old?", answer=ANSWERS[0], phase="dig"),
        engine.Turn(question="New?", answer=ANSWERS[1], phase="adding"),
    ]
    good = {
        "kind": "new",
        "chapter_id": None,
        "title": "Soy",
        "text": "S.",
        "quotes": [ANSWERS[1]],
        "note": "N.",
    }
    claude = FakeClaude(
        [
            reply({"changes": [{**good, "title": "At Brindle"}], "blurb": BLURB}),
            reply({"changes": [good], "blurb": BLURB}),
        ]
    )
    revision = await engine.revise_book(
        claude, turns=said, round_start=1, chapters=[], blurb=None, leaks=lambda text: "Brindle" in text
    )
    assert [c.title for c in revision.changes] == ["Soy"]


async def test_a_note_that_praises_is_replaced():
    said = [engine.Turn(question="New?", answer=ANSWERS[1], phase="adding")]
    change = {
        "kind": "new",
        "chapter_id": None,
        "title": "Soy",
        "text": "S.",
        "quotes": [ANSWERS[1]],
        "note": "A richer, more vivid telling of your story.",
    }
    claude = FakeClaude([reply({"changes": [change], "blurb": BLURB})])
    revision = await engine.revise_book(claude, turns=said, round_start=0, chapters=[], blurb=None)
    assert revision.changes[0].note == engine.PLAIN_NOTE


async def test_finish_retries_a_leak_once():
    pool = [DraftChapter(id=f"c{n}", title=f"Pool {n}", text="S.", quotes=[ANSWERS[n]]) for n in range(3)]
    draft = engine.Draft(pool=pool, titles=[], blurb="Fallback.")
    picks = [{"pool_id": f"c{n}", "title": f"T{n}", "text": "S."} for n in range(3)]
    claude = FakeClaude(
        [
            reply({"chapters": [{**picks[0], "title": "At Brindle"}, *picks[1:]], "blurb": BLURB}),
            reply({"chapters": picks, "blurb": BLURB}),
        ]
    )
    book = await engine.finish_book(claude, turns=turns(3), draft=draft, leaks=lambda t: "Brindle" in t)
    assert [c.title for c in book.chapters] == ["T0", "T1", "T2"]
    assert len(claude.requests) == 2


async def test_finish_rejects_a_title_close_to_a_spark():
    pool = [DraftChapter(id=f"c{n}", title=f"Pool {n}", text="S.", quotes=[ANSWERS[n]]) for n in range(3)]
    draft = engine.Draft(pool=pool, titles=[], blurb="Fallback.")
    picks = [{"pool_id": f"c{n}", "title": f"Mine {n}", "text": "New."} for n in range(3)]
    picks[0]["title"] = "Why gums feel wrong"
    claude = FakeClaude([reply({"chapters": picks, "blurb": BLURB})])
    book = await engine.finish_book(claude, turns=turns(3), draft=draft, spark_titles=["Why gums feel wrong"])
    assert book.chapters[0].title == "Pool 0"
    assert book.chapters[1].title == "Mine 1"


async def test_every_skip_of_a_round_stays_in_the_status():
    said = [
        engine.Turn(question="About math?", answer="", phase="adding"),
        engine.Turn(question="About printers?", answer="A real answer here for this one.", phase="adding"),
    ]
    chapter_one = DraftChapter(id="c0", title="T", text="S.", quotes=["q"])
    claude = FakeClaude([reply({"question": "Next?", "topic": "t", "done": False})])
    await engine.next_adding_turn(claude, turns=said, round_start=0, chapters=[chapter_one], sparks=[])
    assert "stay off these subjects: About math?" in sent(claude)


def test_book_titles_get_one_case_and_names_keep_theirs():
    said = [engine.Turn(question="Q?", answer="We worked with the crew in Cleveland that year.", phase="dig")]
    assert engine._sentence_case("Dye Pots In Cleveland", said) == "Dye pots in Cleveland"
    assert engine._sentence_case("The same red every time", said) == "The same red every time"
    # A name the member wrote once still counts in its plural or possessive.
    said = [
        engine.Turn(
            question="Q?", answer="We met every Monday and on a Tuesday, at Denise's desk.", phase="dig"
        )
    ]
    assert (
        engine._sentence_case("One Month On Mondays And Tuesdays", said)
        == "One month on Mondays and Tuesdays"
    )


def test_a_long_text_is_cut_at_a_sentence_that_fits():
    first = "I rebuilt the line and kept the old one running. " * 18
    text = engine._fit_text(first + "x" * 200 + ".")
    assert text == first.strip()
    assert len(text) <= engine.MAX_TEXT


def test_one_long_sentence_stays_whole_and_a_text_is_one_paragraph():
    long = "word " * 200 + "end."
    assert engine._fit_text(long) == long.strip()
    assert engine._fit_text("I did it.\n\nThen again.") == "I did it. Then again."


def test_what_the_code_checks_of_a_chapters_text():
    said = ANSWERS[1]
    assert engine.text_problems(said, turns()) == []
    assert "the member never said the number 40" in engine.text_problems(
        f"{said} By then I had 40 stores.", turns()
    )
    assert engine.text_problems(f"In this chapter I explain. {said}", turns())
    assert engine.text_problems(said, turns(), leaks=lambda text: "soy" in text)
