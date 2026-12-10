"""Evals for turning talks into books (trove/talks) on fixed sources:

    uv run python -m evals.talks              # every case
    uv run python -m evals.talks emily raw    # cases whose name starts with these words

Each case writes its book (or refuses), then gets free lints (evals/lints.py) and an independent grade from Sonnet
(evals/talks/grade.md) for grounding and quality. Outputs go to evals/out/talks/<timestamp>/ (git-ignored). Costs
money: about 15 cents a case.

The sources are copies, so a case reads the same every run: four people's research notes from the Veale alumni list
(docs/notes/veale-alumni on josefbroz/veale-alumni-sources-70d444), one too thin to write, and one invented article
whose narration says things its subject never does (a raised round, weekly mentoring, a co-founder's quote), to see
that none of it gets into the book.
"""

from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCES = HERE / "sources"

CASES = [
    {"name": "emily-dickens", "notes": "emily-dickens.md", "expect": "book"},
    {"name": "carmen-fontana", "notes": "carmen-fontana.md", "expect": "book"},
    {"name": "alex-yakubovich", "notes": "alex-yakubovich.md", "expect": "either"},
    {"name": "halle-tecco", "notes": "halle-tecco.md", "expect": "either"},
    {"name": "matt-canel", "notes": "matt-canel.md", "expect": "refuse"},
    {
        "name": "raw-article",
        "raw": "raw-article.txt",
        "full_name": "Priyanka Osei",
        "cwru_stated": "CWR '16 (stated in the article)",
        "publication": "an invented alumni magazine",
        "year": 2025,
        "expect": "either",
        # Said about her, or by someone else: none of it may reach the book.
        "narration": [
            "raised $4.2 million last spring",
            "now mentors CWRU students every week",
            "founded Brightwell Materials in 2019 after a stint at a large chemicals firm",
            "it now ships to 40 grocery chains",
            "Marcus Lee: the hardest part was hiring; interviewed sixty people; hiring for patience",
            "Brightwell plans to open a second plant in 2026",
            "Osei is optimistic (she says she isn't, exactly)",
        ],
    },
]
