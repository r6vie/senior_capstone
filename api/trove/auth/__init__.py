"""Accounts and sign-in: email + password, revocable bearer sessions, and attempt limits.

Also the member's settings: their student/alumni and founder context, the contact details shared
on a yes (`contact_details_of`), the email switch, and deleting the account (other features clean
up through `on_account_deleted`).

Owns the `users`, `sessions`, `auth_attempts`, `invites` and `book_claims` collections. Other features get the signed-in
user with `Depends(get_current_user)` from `trove.auth.service`; they never read these
collections directly.

Membership (docs/trove.md §9.2): anyone can sign up with any email and confirms a 6-digit code sent to it
(`verification.py`), or signs up with a single-use invite from a verified member and skips it (`invites.py`).
Accounts made before this existed count as verified.

A forgotten password is reset with the same kind of emailed code (`verification.py`); a reset
signs the member out everywhere.

`claims.py` keeps the private claim records of books made for people who haven't joined yet (the person's
email and source notes). No route returns them.
"""
