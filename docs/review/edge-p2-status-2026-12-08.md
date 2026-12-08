# Edge-case P2s: status on josef/edge-p2-sweep (2026-12-08)

This covers every P2 in the edge-case report of 2026-12-07 (`EDGE-CASES-2026-12-07.md`, P2 section). Each proof test was run against the batch at 17f563d. The fixes are in **42d9acf**, which is on top of 17f563d.

The proofs I used now live in the feature test files, and the `test_zz_edge_*.py` copies are gone:
- the ß test is in `test_verification.py`;
- the notification-records test is in `test_notifications.py`;
- every other fix has its own new tests next to the feature's existing ones.

Checkouts, meetings and messaging belong to Trove API, and search belongs to trove-search, so their rows are listed but not touched here.

| Area | P2 | Status |
|---|---|---|
| Auth | Email folding: `casefold()` turns ß into ss | **Fixed, 42d9acf.** One `email_key()` (strip and `lower()`) for sign-up, sign-in, reset and delete. Test: `test_an_email_with_sharp_s_keeps_its_own_mailbox`. |
| Auth | Login is limited per IP only | **Fixed, 42d9acf.** An account pauses after 20 wrong passwords in 15 minutes, from any address, with a 429 and Retry-After. A password reset lifts the pause, so a stranger can't lock the owner out. Test: `test_many_addresses_guessing_at_one_account_are_paused_until_a_reset`. |
| Auth | Names accept control characters | **Fixed, 42d9acf.** Names, book titles, chapter titles and an own title refuse control characters (Cc), line and paragraph separators, and the bidi overrides and isolates. Other format characters (Cf) are still allowed, because ZWJ and ZWNJ are needed in Persian, Indic and emoji names. Tests: `test_names_are_one_line_of_plain_text`, plus new cases in the book-edit and own-title tests. |
| Auth | Invite holes (3 items) | **Already fixed, 68e6142.** Invites were removed, and the proofs fail with KeyError `link`. |
| Auth | **[Josef]** Sign-up answers 409 for an existing verified email | **Product question:** "Sign-up says 'an account with this email already exists' (409), so anyone can check whether an address is on Trove; forgot-password and resend never reveal that. Should sign-up answer the same as for a new address and email the owner 'you already have an account, sign in or reset your password' instead, or is the 409 fine?" |
| Notifications | Notification records outlive the account | **Fixed, 42d9acf.** Notifications registers an `on_account_deleted` hook. Test: `test_deleting_an_account_leaves_no_notification_records`. |
| Notifications | Event emails are never retried; a "pending" record blocks a retry | **Fixed, 42d9acf.** A send that fails for a passing reason (timeout, connection, 429, 5xx) is tried again in the same call after 2 s and then 10 s. A refusal is not retried. A record stuck "pending" for 10 minutes can be taken over. Tests are in `test_brevo_send.py`. Still not covered: an email that fails all 3 tries in a row is not tried again later. That would need the message stored and a scheduled job, and the app has neither. |
| Interview and AI | Slow question write lands after the member answered | **Already fixed, 4c3e393.** |
| Interview and AI | Outage first means no alert email | **Already fixed, 4c3e393.** |
| Interview and AI | Résumé redaction is ASCII-only | **Already fixed, 4c3e393.** |
| Interview and AI | GET /status is `no-store` in production | **Already fixed, 4c3e393.** |
| Interview and AI | Suspected: the probe slot goes to the final look | **Confirmed and fixed, 42d9acf.** The answer route ran the next question and the final look side by side. Right after an away, if the look took the one probe, the question got a 503 although the AI was back. Now, while the breaker has a reason, the question goes first and the look follows. Test: `test_right_after_an_away_the_next_question_goes_before_the_final_look`, which fails without the fix. |
| Interview and AI | Suspected: one breaker covers every model | **Checked, kept.** Billing, auth and budget are account-wide, so one breaker is right for them. An outage reason is set only after the SDK's own retries, and holds for 60 s. A per-model breaker would let each model send its own probe into an overloaded API. Revisit only if one model's overload is ever seen to hold the others back. |
| Books and seeding | Reseeding leaves stale search tags | **Already fixed, b18259a.** |
| Books and seeding | The check-out page ignores `unclaimed` | **Already fixed, b18259a.** |
| Books and seeding | `tag_books.py` saves nothing until every call finishes | **Fixed, 42d9acf.** Each book is saved as its call returns, and `--missing` tags only books with no catalogue entries yet. Only the script changed; `discovery/tagging.py` is untouched. Test: `test_the_backfill_saves_each_book_as_it_goes_and_missing_picks_up_the_rest`. |
| Books and seeding | The interview half of `migrate_chapter_text` has no compare-and-set | **Fixed, 42d9acf.** The write filters on every field it read, so a member's save in between wins, and the interview is left for the next run. Test: `test_a_member_saving_mid_run_keeps_their_newer_interview`. |
| Books and seeding | **[Josef]** A claimed-then-deleted book comes back on a reseed | **Already fixed, 9dafb8e.** Deleting the account buries the claimed book (tombstone "deleted"), and reseeding skips it until `--unforget KEY`. |
| Seeding (Quality nit) | A claimed person's file blocks the whole seed | **Fixed, 42d9acf.** The dry run prints `skip   KEY: NAME has claimed this book; seeding won't change it`, the rest are seeded, and `--write` reports "Skipped 1 book claimed by its member". The claimed book is never written. Test: `test_a_claimed_book_is_left_alone_and_the_rest_are_seeded`. |
| Seeding (Quality nit) | "1 books" | **Fixed, 42d9acf.** Every count in the seeder, plus `tag_books.py`'s total, says "1 book" / "2 books" (and "1 chapter"). |
| Checkouts | "Not yet" sticks | Skipped: Trove API owns it. The proof fails on 17f563d. |
| Meetings | Zones at :45 offsets | Skipped: Trove API owns it. The proofs fail on 17f563d. |
| Meetings | No indexes on `meetings` | Skipped: Trove API owns it. |
| Checkouts | Report and cancel aren't atomic | Skipped: Trove API owns it. |
| Checkouts | Cancel after the meeting skips the 30-day rule | Skipped: Trove API owns it. The proof fails on 17f563d. |
| Checkouts | Start note and card draft for a reader who'll be refused | Skipped: Trove API owns it. |
| Checkouts | Start note and card draft give 503 without `code` | Skipped: Trove API owns it. |
| Checkouts | **[Josef]** Conversation lines differ from the ends table | **Product question:** "The conversation has no line for a cancel before the yes, for the yes itself, or for met / not met; the meeting cancel says 'cancelled this checkout'; and a 'video link' line is posted, which the brief forbids. Should the server post the lines from the ends table, or should the web draw these moments from the checkout's status instead?" |
| Messaging | Own step marked new | Skipped: Trove API owns it. The proof fails on 17f563d. |
| Messaging | A cancel email can be swallowed by the 10-minute gap | Skipped: Trove API owns it. |
| Checkouts | Sample books can be checked out | Skipped: Trove API owns it. |
| Checkouts | Notice duration | **Already fixed, eada41e.** |
| Messaging | Invisible messages are accepted | Skipped: Trove API owns it (messaging; the shared `NonEmptyText` in `core/models.py` was left unchanged). |
| Messaging | **[Josef]** Message length 2,000 vs 1,000 | **Product question:** "Messages allow 2,000 characters in the code and the plan, but the brief says 1,000. Which is right?" |
