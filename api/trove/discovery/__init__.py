"""Finding books: shelves by category, smart search, "the Librarian recommends" and
recommending a book to someone (docs/trove.md §5).

Owns `recommendations`, the signed-in member's short-lived, grounded Librarian pick (or, after a failed call, a
30-minute wait before asking again), and `weekly_picks`, the
library's general pick for everyone without a book on the shelf (one book and quote per ISO week). Claude chooses
among eligible books using author-approved public text; discovery validates the choice and evidence.
Reads book content through `trove.books`; it never reads the books collection directly. Legacy
`match_profiles` records are touched only for account-deletion cleanup.
"""
