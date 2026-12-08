# Architecture

How Trove is put together. For what the product is, see [trove.md](trove.md).

## Overview

```
Browser ── web/ (React, Vite) ── /api/* ──► api/ (FastAPI) ──► MongoDB Atlas
                                                  └──────────► Claude (Anthropic API)
                                                  └──────────► SMTP (email)
```

In development, Vite serves the app on `:5173` and forwards `/api/*` to FastAPI on `:8000`,
removing the `/api` prefix. The frontend never talks to MongoDB or Claude directly.

## Backend

- `trove/main.py` builds the app. It lists every feature's router (`ROUTERS`) and index setup
  (`INDEX_SETUPS`).
- `trove/core/database.py` connects to MongoDB in the background when the app starts, retrying
  every 5 seconds. Until it's connected, routes that need the database return 503, and
  `/health` reports `"database": false`.
- `trove/core/config.py` reads settings from the root `.env`; real environment variables win.
- **Sessions:** `POST /auth/login` (and `/auth/verify`) starts a 30-day session: a random token
  in an HttpOnly, SameSite=Lax cookie (`__Host-trove_session`, Secure, over https; `trove_session`
  on http://localhost, where Secure can't hold), also returned in the body for the API docs and
  scripts, which send it as `Authorization: Bearer`. A request signed in by the cookie that changes
  something must carry `X-Trove-CSRF: 1`, which another site can't add. `POST /auth/logout` ends
  the session and clears the cookie. Only the token's SHA-256 hash is stored, in `sessions`, with a
  TTL index for expiry. `get_current_user` checks the session and
  the account on every request, in one database trip (a `$lookup`, so MongoDB 5.0 or later).
- **Speed:** the database is in the cloud, so every trip costs a network delay (tens of
  milliseconds). A route that shows a list reads each kind of related data once for the whole
  list (`$in`), not once per item, and runs independent reads together with `asyncio.gather`. See
  `Lookups` in `trove/checkouts/router.py`.
- **Errors:** validation errors never echo submitted values, and database errors become a
  generic 503. Every response is `Cache-Control: no-store` except the API docs.

### Data ownership

| Collection | Owner | Notes |
|---|---|---|
| `users` | auth | Unique on `email` (stored lowercase); optional member-supplied current-student/alumni affiliations and founder status |
| `sessions` | auth | Token hash, expiry via TTL index |
| `auth_attempts` | auth | Rate-limit counters, TTL index |
| `notifications` | notifications | One document per email sent, `_id` = dedupe key |
| `email_outbox` | notifications | An email whose send failed, with its rendered message (no unsubscribe token, no address), `_id` = dedupe key; tried again after 1 min, 10 min, 1 h and 6 h, then given up |
| `checkouts` | checkouts | One per checkout. `open` is true while requested or accepted; unique on reader + book while open. Unanswered ones expire on read, no background job. After "Did you meet?": `status` `returned`, each person's private answer under `answers.<user id>`, and `met` (a Past meet). Overdue readings return on read too |
| `messages` | messaging | One per message or app note (`sender_id` null for a note), with the checkout id and both people. The checkout note isn't copied here |
| `message_threads` | messaging | One per checkout (`_id` = checkout id): each person's last read, latest incoming message and last email, for the private marker and the 10-minute email gap |
| `recommendations` | discovery | One seven-day Librarian pick per member; invalidated when either public book changes or the recommended book leaves the shelf |
| `match_profiles` | discovery | Legacy D3 extraction cache; no longer written after direct Librarian selection, retained for account-deletion cleanup |

Each new feature adds its rows here in the PR that creates its collections.

## AI

- All Claude calls go through `trove.ai.client.Claude`. It sets the model (`ANTHROPIC_MODEL`,
  default `claude-opus-5-5`) and turns on server-side refusal fallback for models that support
  it. A refusal raises `ClaudeRefused` rather than coming back as a normal response.
- Prompts are Markdown files in `trove/ai/prompts/<feature>/`, loaded with `load_prompt`. Keep the
  prompt prefix stable (no dates or member data in it) so prompt caching works.
- `api/evals/` runs a feature's prompts on fixed test personas against the real API, and saves
  the outputs for people to read and compare.

## Frontend

- `src/app/App.tsx` is the route table. Pages live in `src/features/<feature>/`.
- `src/api/client.ts` is an `openapi-fetch` client typed by the generated `src/api/schema.ts`. The
  browser sends the session cookie itself; a middleware adds the `X-Trove-CSRF` header.
- **Every page** names the browser tab with `usePageTitle("…")` (`src/ui/usePageTitle.ts`): "<title> · Trove".
  After a page change, focus moves to the new page's `h1` unless the page placed it itself
  (`src/ui/usePageFocus.ts`). A page that throws shows a short error in place of the page, with the
  top bar still working (`src/ui/ErrorBoundary.tsx`); `main.tsx` has a last one around the whole app.
- `src/features/auth/AuthProvider.tsx` holds the signed-in member. `RequireAuth` guards pages that
  need a session; the page waits for `GET /auth/me` to say who is signed in.
- **Loading:** pages appear whole. A page renders `<PageLoading />` (`src/ui/Loading.tsx`) while it
  fetches what it needs to show, and the `LoadingGate` in `App.tsx` keeps the screen hidden until none
  is left, with a still placeholder after 200ms. Signed-in pages are split out with `lazy` and preloaded
  once the first screen is up.
- Design tokens are CSS variables in `src/ui/styles.css`. The look is the Manga screentone design system:
  rules in `docs/design/system.md`, reference CSS in `docs/design/system/tokens.css`.

## Hosting

For going live, the API also serves the built website (`trove/serve.py`), so one service answers both.
See [deploy.md](deploy.md).

## Testing

- **API:** pytest with an async HTTP client against the real app.
  - Database tests use a real MongoDB and a throwaway `trove_test_*` database. Locally that's
    the cluster in `.env` (or `TROVE_TEST_MONGODB_URI`); in CI it's a MongoDB service container.
  - Claude is replaced by `FakeClaude`.
- **Web:** Vitest with jsdom and Testing Library.
- **CI** (`.github/workflows/ci.yml`) runs lint, format, tests, the API-client freshness check,
  type-checking and the production build on every PR. `scripts/check.py` runs the same steps
  locally.
