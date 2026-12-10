"""Turning talks into books (trove/talks): the person's words, the checks, and refusing thin material."""

import json

import pytest

from tests.fakes import FakeClaude, text_message
from trove.books.unclaimed import SeedPerson
from trove.discovery.facts import Facts
from trove.interview.facts import FACTS_MODEL, read_facts
from trove.talks import seed, sources, writer
from trove.talks.sources import Material, Passage, SourceInfo, Spend

NOTES = """# Rosa Tamm
- CWRU tie: CWR '15, chemistry (stated in the article)
- What they do: Founder of an invented company
- Verdict: strong

## Source 1: An invented interview
- URL: https://example.com/rosa
- Publication, date: Invented Alumni Magazine (Alumni Office), March 2024
- Type: Q&A

### Quotes (verbatim)
1. [context: the first batch] "I grew the first batch in a plastic tub under my desk and it smelled like a basement."
2. [why it failed] “We lost three grow rooms in one August because the air handling couldn't keep up.”

### Facts stated about them
- Raised four million dollars.

## Possible chapter topics (from the additional source; quote numbers refer to it)
- Humidity

## Additional source: A podcast
- URL: https://example.com/pod
- Publication, date: Invented Podcast, 2025
- Type: transcript

### Quotes (verbatim)
1. [saying no] "I turned the order down on a phone call in my car … and then sat there for twenty minutes."
"""

PASSAGES = [
    "I grew the first batch in a plastic tub under my desk and it smelled like a basement, which was fine by me.",
    "We lost three grow rooms in one August because the air handling couldn't keep up, and I learned more about "
    "air that month than in four years of engineering.",
    "I turned the order down on a phone call in my car in the parking lot and then sat there for twenty minutes.",
    "Find the boring problem in the middle. Nobody wants to talk about pallets, but your foam has to survive the "
    "wrap machine at the distribution center.",
    "I'm not optimistic, exactly. I'm stubborn, and from the outside those look the same, at least to investors.",
    "The material is the fun part, and everybody wants to talk about it at parties and in pitch meetings. We "
    "redesigned our corners four times for one machine in Ohio, and each time the machine was right and we were "
    "wrong about what a corner is for.",
]


def material(passages=PASSAGES) -> Material:
    return Material(
        key="rosa-tamm",
        full_name="Rosa Tamm",
        cwru_stated="CWR '15, chemistry",
        what_they_do="Founder of an invented packaging company",
        sources=[SourceInfo(publication="Invented Magazine", year=2024, url="https://example.com/rosa")],
        passages=[Passage(context=f"note {n}", words=words) for n, words in enumerate(passages)],
    )


def chapter(n: int, quote: str | None = None) -> dict:
    title = ["The tub under my desk", "What the air does in August", "Saying no from the car", "Pallets"][n]
    return {
        "title": title,
        "text": f"I can tell this one in the first person, number {n}.",
        "quotes": [quote or " ".join(PASSAGES[n].split()[:9])],
    }


def draft(**changes) -> dict:
    return {
        "material": [{"name": "tub", "passage": PASSAGES[0]}],
        "enough": True,
        "not_enough_because": "",
        "title": "A box that used to be alive",
        "blurb": "I grew packaging in a tub under my desk. I still think air matters more than recipes.",
        "chapters": [chapter(0), chapter(1), chapter(2)],
        "about_line": "I grow packaging that used to be alive.",
        "about_quote": "I grew the first batch in a plastic tub",
        "ask_me_about": ["Humidity in grow rooms", "Turning down a big order", "The wrap machine"],
        **changes,
    }


def reply(payload: dict) -> object:
    return text_message(json.dumps(payload))


PHRASES = [
    {"kind": "organization", "text": "Invented Packaging Co"},
    {"kind": "field", "text": "Materials"},
    {"kind": "milestone", "text": "Raised a seed round"},
]
FACTS = {
    "schools": [
        {"school": "CWRU", "degree": "BS", "year": 2015},
        {"school": "CWRU", "degree": "MBA", "year": 2019},
    ],
    "phrases": PHRASES,
}


def facts() -> object:
    return reply(FACTS)


def audit(*problems: dict) -> object:
    return reply({"problems": list(problems)})


def sent(claude: FakeClaude, n: int) -> str:
    return "".join(
        block if isinstance(block, str) else block["text"]
        for block in [claude.requests[n]["messages"][0]["content"]]
    )


def fact_sent(claude: FakeClaude) -> str:
    return claude.fact_requests[-1]["messages"][0]["content"]


# Their words


def test_notes_give_only_the_quotes_as_their_words(tmp_path):
    path = tmp_path / "rosa-tamm.md"
    path.write_text(NOTES, encoding="utf-8")
    found = sources.parse_notes(path)
    assert (found.key, found.full_name) == ("rosa-tamm", "Rosa Tamm")
    assert found.cwru_stated == "CWR '15, chemistry (stated in the article)"
    assert [(s.publication, s.year, s.kind, s.url) for s in found.sources] == [
        ("Invented Alumni Magazine", 2024, "Q&A", "https://example.com/rosa"),
        ("Invented Podcast", 2025, "transcript", "https://example.com/pod"),
    ]
    assert [p.context for p in found.passages] == ["the first batch", "why it failed", "saying no"]
    assert found.passages[1].words.startswith("We lost three") and found.passages[2].source == 1
    words = " ".join(p.words for p in found.passages)
    assert "four million" not in words and "Humidity" not in found.model_dump_json()
    # What the source says about them is kept apart: for the about line and hidden search facts only.
    assert found.facts_stated == ["Raised four million dollars."]
    assert found.what_they_do == "Founder of an invented company"


def test_a_quote_must_be_their_words_word_for_word_and_cross_no_cut():
    words = material(
        [
            "We genuinely care about making sure that … we're wildly successful for [our customers] every single year."
        ]
    )
    assert words.find("“We genuinely care about making sure that") == 0
    assert words.find("making sure that we're wildly successful") is None  # crosses the editor's cut
    assert words.find("successful for our customers every single") is None  # the brackets aren't theirs
    assert words.find("every single year") is None  # too short to show anything
    assert words.find("We truly care about making sure that") is None


# Writing and refusing


async def test_thin_material_is_refused_before_anything_is_spent():
    claude = FakeClaude([])
    written = await writer.write_book(claude, material(PASSAGES[:3]))
    assert written.book is None and written.refused.startswith("Too thin: 3 passages")
    assert claude.requests == [] and written.spend.calls == 0


async def test_the_writer_can_say_there_is_no_book():
    claude = FakeClaude([reply(draft(enough=False, not_enough_because="Every answer is the same pitch."))])
    written = await writer.write_book(claude, material())
    assert written.refused == "Not enough for a book: Every answer is the same pitch."


async def test_a_clean_draft_becomes_a_seed_file_with_the_author_page():
    lines = [
        {"chapter": n, "line": f"The {word} line"} for n, word in ((1, "first"), (2, "second"), (3, "third"))
    ]
    claude = FakeClaude(
        [reply(draft()), audit()],
        facts=[facts()],
        fits=[text_message(json.dumps({"lines": lines, "topics": []}))],
    )
    written = await writer.write_book(claude, material())
    assert written.refused is None and [n for n, _ in written.rounds] == [1]
    assert [r["model"] for r in claude.requests] == [writer.WRITE_MODEL, writer.AUDIT_MODEL]
    assert [r["model"] for r in claude.fact_requests] == [FACTS_MODEL]
    assert "note 0" in sent(claude, 0) and "chemistry" not in sent(claude, 0)
    # The about line may name the company the source says they built; the audit knows it's for that line only.
    assert "<what_the_source_says>\n- Founder of an invented packaging company" in sent(claude, 0)
    assert "<what_the_source_says>" in sent(claude, 1)
    assert "CWRU tie: CWR '15, chemistry" in fact_sent(claude) and "What they do: Founder" in fact_sent(
        claude
    )
    file = seed.seed_file(material(), written.book)
    SeedPerson.model_validate(file)
    # Topics left off still make a file: the backfill writes them later.
    written.book.ask_me_about = None
    assert seed.seed_file(material(), written.book)["ask_me_about"] == []
    assert file["source_line"] == "Written from their words in Invented Magazine (2024)"
    assert file["source_url"] == "https://example.com/rosa"
    # The MBA year isn't in what the source states, so only the BS stands.
    assert file["cwru"] == [{"school": "CWRU", "degree": "BS", "year": 2015}]
    assert file["facts"] == {"phrases": PHRASES}
    assert file["design"] == seed.design_for("rosa-tamm")
    # The contents lines come from the step every book's lines come from (books/lines.py), and the sources from the notes.
    assert [c["contents_line"] for c in file["chapters"]] == [
        "The first line",
        "The second line",
        "The third line",
    ][: len(file["chapters"])]
    assert file["sources"] == [
        {"name": "Invented Magazine", "url": "https://example.com/rosa", "year": 2024, "kind": "article"}
    ]


async def test_problems_get_one_rewrite_and_are_checked_again():
    invented = chapter(2, quote="I said no to the shoe company on the spot")
    first = draft(chapters=[chapter(0), chapter(1), invented])
    claude = FakeClaude(
        [
            reply(first),
            audit(
                {"where": "blurb", "words": "air matters more", "why": "She never compares air with recipes."}
            ),
            reply(draft(blurb="I grew packaging in a tub under my desk.")),
            audit(),
        ]
    )
    written = await writer.write_book(claude, material())
    assert written.book is not None and written.book.blurb == "I grew packaging in a tub under my desk."
    first_round = {p.where for p in written.rounds[0][1]}
    assert first_round == {"chapter 3", "blurb"}
    assert "<your_draft>" in sent(claude, 2) and "She never compares air with recipes." in sent(claude, 2)
    assert "None of its quotes is copied word for word" in sent(claude, 2)


async def test_a_chapter_still_failing_is_dropped_and_too_few_left_is_refused():
    bad = chapter(2, quote="I said no to the shoe company on the spot")
    four = draft(chapters=[chapter(0), chapter(1), chapter(2), chapter(3, quote=PASSAGES[3][:60])])
    unsupported = {"where": "chapter 4", "words": "Pallets", "why": "Unsupported."}
    claude = FakeClaude([reply(four), audit(unsupported)] * (writer.MAX_REWRITES + 1), facts=[facts()])
    written = await writer.write_book(claude, material())
    assert written.book is not None and written.dropped == ["Pallets"] and len(written.book.chapters) == 3

    claude = FakeClaude(
        [reply(draft(chapters=[chapter(0), chapter(1), bad])), audit()] * (writer.MAX_REWRITES + 1)
    )
    written = await writer.write_book(claude, material())
    assert written.book is None and written.refused.startswith("Only 2 chapters held up")


async def test_a_blurb_still_failing_refuses_the_book():
    problem = {"where": "blurb", "words": "air matters", "why": "Stronger than she said."}
    claude = FakeClaude([reply(draft()), audit(problem)] * (writer.MAX_REWRITES + 1))
    written = await writer.write_book(claude, material())
    assert written.book is None and "blurb: Stronger than she said." in written.refused


async def test_a_sentence_still_failing_is_cut_when_enough_is_left():
    text = (
        "I grew it in a tub. It smelled like a basement. I sold it to forty chains. The air was the problem."
    )
    chapters = [chapter(0) | {"text": text}, chapter(1), chapter(2)]
    problem = {"where": "chapter 1", "words": "forty chains", "why": "She never gave a number."}
    claude = FakeClaude(
        [reply(draft(chapters=chapters)), audit(problem)] * (writer.MAX_REWRITES + 1), facts=[facts()]
    )
    written = await writer.write_book(claude, material())
    assert (
        written.book.chapters[0].text
        == "I grew it in a tub. It smelled like a basement. The air was the problem."
    )
    assert written.cut == ["chapter 1: I sold it to forty chains."] and written.dropped == []


async def test_a_page_line_still_failing_is_left_off_not_the_book():
    problems = [
        {"where": "about_line", "words": "used to be alive", "why": "Stronger than she said."},
        {"where": "ask_me_about", "words": "Humidity in grow rooms", "why": "She said air handling."},
    ]
    claude = FakeClaude([reply(draft()), audit(*problems)] * (writer.MAX_REWRITES + 1), facts=[facts()])
    written = await writer.write_book(claude, material())
    assert written.book.about_line is None and written.left_off == ["about_line", "ask_me_about"]
    assert written.book.ask_me_about == ["Turning down a big order", "The wrap machine"]
    file = seed.seed_file(material(), written.book)
    assert "about_line" not in file and SeedPerson.model_validate(file)


@pytest.mark.parametrize(
    ("changes", "where", "why"),
    [
        (
            {"chapters": [chapter(0), chapter(1), chapter(0) | {"title": "Again"}]},
            "chapter 3",
            "only on passages",
        ),
        ({"blurb": "Write to me at rosa@example.com, any time."}, "blurb", "contact details"),
        ({"ask_me_about": ["Air"]}, "ask_me_about", "2 to 3 topics"),
        ({"about_quote": "I grow packaging that used to be alive"}, "about_line", "word for word"),
        ({"chapters": [chapter(0), chapter(1)]}, "title", "2 chapters"),
        ({"title": "One two three four five six seven eight"}, "title", "Over 7 words"),
    ],
)
def test_what_code_checks(changes, where, why):
    found = writer.check(material(), writer.TalkDraft.model_validate(draft(**changes)))
    assert any(p.where == where and why in p.why for p in found), found


def test_a_clean_draft_passes_the_code_checks():
    assert writer.check(material(), writer.TalkDraft.model_validate(draft())) == []


async def test_a_raw_source_keeps_only_what_is_really_in_it():
    text = "Rosa Tamm grew a box. “I grew the first batch in a plastic tub under my desk,” she said."
    claude = FakeClaude(
        [
            reply(
                {
                    "passages": [
                        {
                            "context": "first batch",
                            "words": "I grew the first batch in a plastic tub under my desk",
                        },
                        {
                            "context": "made up",
                            "words": "I raised four million dollars last spring from investors",
                        },
                        {"context": "too short", "words": "she said"},
                    ]
                }
            )
        ]
    )
    spend = Spend()
    found = await sources.extract(
        claude,
        key="rosa-tamm",
        full_name="Rosa Tamm",
        text=text,
        info=SourceInfo(publication="X"),
        spend=spend,
    )
    assert [p.words for p in found.passages] == ["I grew the first batch in a plastic tub under my desk"]
    assert claude.requests[0]["model"] == sources.EXTRACT_MODEL and spend.calls == 1


def test_a_source_line_names_every_source_and_no_pronoun():
    two = material()
    two.sources.append(SourceInfo(publication="Invented Podcast"))
    assert (
        seed.source_line(two) == "Written from their words in Invented Magazine (2024) and Invented Podcast"
    )
    two.sources.append(SourceInfo(publication="Invented Magazine", year=2022))
    assert (
        seed.source_line(two)
        == "Written from their words in Invented Magazine (2022, 2024) and Invented Podcast"
    )


def test_a_publication_is_named_without_its_notes():
    assert sources._publication("CWRU Newsroom (by A Writer, a fellow), February 23, 2026") == (
        "CWRU Newsroom",
        2026,
    )
    assert sources._publication("A podcast (host X), episode 47 (undated; after the 2019 sale)") == (
        "A podcast",
        None,
    )


async def test_reading_facts_from_nothing_costs_nothing():
    claude = FakeClaude([])
    assert await read_facts(claude, "  ", kind="a résumé") == (Facts(), 0.0)
    assert claude.fact_requests == []


def test_since_keeps_recent_and_undated_sources_and_their_words():
    found = material()
    found.sources = [
        SourceInfo(publication="Old", year=2014),
        SourceInfo(publication="New", year=2019),
        SourceInfo(),
    ]
    found.passages[0].source, found.passages[1].source, found.passages[2].source = 0, 1, 2
    recent = sources.since(found, 2017)
    assert [s.publication for s in recent.sources] == ["New", ""]
    assert PASSAGES[0] not in [p.words for p in recent.passages] and recent.passages[0].source == 0


def test_a_publication_named_by_its_web_address_isnt_a_way_to_reach_them():
    found = material()
    found.sources = [
        SourceInfo(publication="arilewis.com blog", year=2020),
        SourceInfo(publication="Technical.ly", year=2025),
        SourceInfo(publication="Crain's", year=2019),
    ]
    assert (
        seed.source_line(found)
        == "Written from their words in a web publication (2020, 2025) and Crain's (2019)"
    )


def test_a_book_that_cant_be_seeded_is_kept_as_written(tmp_path, monkeypatch):
    from trove.talks import __main__ as cli

    book = writer.TalkBook(
        title="A title",
        blurb="A blurb.",
        chapters=[],
        about_line="Write me at me@example.com",
        ask_me_about=None,
    )

    async def written(_materials):
        return [writer.Written(book=book)]

    monkeypatch.setattr(cli, "parse_notes", lambda _path: material())
    monkeypatch.setattr(cli, "write_all", written)
    assert cli.main([tmp_path / "x.md"], tmp_path) == 0
    kept = json.loads((tmp_path / f"{material().key}.unseedable.json").read_text())
    assert kept["about_line"] == "Write me at me@example.com" and "facts" in kept
