"""Turning talks into books: a book drafted from a person's own words in a public source (an interview, a Q&A
article, a podcast or a talk), for someone who hasn't joined Trove yet.

Backend only, and not in the product yet (Josef, 2026-12-09): no routes and no screens. It writes files in the
`scripts/seed_unclaimed.py` format (`trove.books.unclaimed`), and is meant to serve a later "upload a talk" flow for
partners too.

    uv run python -m trove.talks NOTES.md [NOTES.md ...] --out FOLDER   # costs money, about 10 cents a book

Owns no collections: it reads files and calls Claude, and the seeder writes the books.

The grounding rule is absolute here (docs/trove.md §4): the book rests only on what the person said, never on
narration or what the source says about them, and every grounding quote is checked word for word in code
(`writer.check`). Thin material is refused with a reason, never padded.
"""
