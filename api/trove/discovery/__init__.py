"""Finding books: shelves by category, smart search, "the Librarian recommends" and
recommending a book to someone (docs/trove.md §5).

Owns `librarian_answers`, "Ask the Librarian" answers (their streamed events) cached per need, reply and
shelf for a week (a prototype, see `ask.py`), and `recommendations`, the signed-in member's short-lived, grounded Librarian pick. Claude chooses
among eligible books using author-approved public text; discovery validates the choice and evidence.
Owns `catalogue`, the Librarian's tags for each shelved chapter, each with the sentence that grounds it
(tagging.py, vocabulary in taxonomy.yaml).
Reads book content through `trove.books`; it never reads the books collection directly. Legacy
`match_profiles` records are touched only for account-deletion cleanup.
"""
