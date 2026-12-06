# Smart search: the Librarian's core

Josef chose the **Leaning Shelf with One Question** (ideas 1 and 2 of the search study, 2026-12-06). A member
types a need. The shelf reacts at once to a word match. Then the Librarian either answers, and 1 to 3 books
lean out, each with a sentence from its chapter and one line on why, or asks one question whose choices
come from the shelf. It can also say plainly that nothing fits. All search needs sign-in, including for
members without a book.

This note covers the core, the eval, and the API and event shape I recommend for the build. No route or UI
exists yet. Code:
- `api/trove/discovery/ask.py`: the core, `librarian` and `cached_librarian`
- `api/trove/ai/prompts/discovery/ask.md`: the prompt
- `api/trove/discovery/instant.py`: the word match
- `api/trove/ai/scripted.py`: `_librarian`, the free demo path
- `api/evals/search/`: the eval
- `api/tests/test_smart_search.py`: the tests

## How the core works

- **The word match first.** Before any call, `instant.py` finds the books a word match would (word forms,
  "premed" = "pre-med", typos, a short synonym list) in about 1 ms. The shelf can brighten those books
  while the Librarian reads. It is also what answers a name, since the Librarian never sees names.
- **One call decides.** Haiku 5.5 gets the whole public shelf as one cached block (book ids, titles, chapter
  titles, each chapter's sentences numbered) and the need after it. Its structured reply is streamed in this
  field order: `decision` (answer, ask or nothing), then the `question` and `options` or the `picks`, then a
  one-line `heading`. Thinking is off and effort is low.
- **Read as it streams.** The server reads each field the moment its closing quote or bracket arrives:
  - The decision goes out first.
  - Each pick goes out as soon as it is complete and checked, while the model is still writing the next one.
  - The heading comes last, so the first pick doesn't wait for it.
- **Grounded, checked in code.** A pick names a chapter and a sentence by number, and the quote shown is
  that sentence of the chapter, word for word. It can't be invented or paraphrased.
  - **Picks are dropped silently** when the chapter isn't on the shelf, the book is the member's own or
    already picked, there are more than 3 picks, the why line is empty or over 160 characters, or the line
    guesses the author's pronouns ("his father", or a he or she the chapter doesn't use for someone else).
  - **Choices keep only books on the shelf.** A choice with no books left is dropped. A question with fewer
    than 2 choices left becomes "nothing".
- **Never a second question.** The follow-up call (need + question + reply) uses a schema whose decision
  can only be answer or nothing.
- **Failures are quiet.** A refusal, an API error, the budget guard or bad JSON ends the stream with
  "nothing" and `failed: true`, never an error page.
- **Cached** for a week per need (and reply), ignoring case and spacing, and per shelf, in
  `librarian_answers` (TTL index). A cache hit replays the stored events at once, after a fresh word match.
  An edited book changes the shelf, so its answers are asked again. A member's own book is never sent, so
  members without a book share one cache. Failures aren't cached.

## Results

39 fixed searches against the 20 sample books (62 chapters):
- 21 clear needs
- 7 vague ones ("I'm a junior and I feel behind")
- 3 keywords, 2 names and 4 misspellings or other word forms
- 2 that nothing on the shelf answers

A few searches where either asking or answering is fair are marked "may" and not scored on the decision:
"I want to start a company", "everyone in my lab seems smarter than me", and the bare words "premed" and
"entrepeneur". When the Librarian asks, the eval replies with its first choice and scores that answer.

    cd api && uv run python -m evals.search          # free: today's literal search and the word match
    cd api && uv run python -m evals.search --ask    # adds the Librarian: about 45 calls, under 2¢

Last run, Haiku 5.5:

| measure | score |
|---|---|
| right decision: asks on vague needs, answers clear ones, nothing when nothing fits | 32/33 |
| clear needs: an expected chapter among the picks | 29/29 |
| vague needs, after one reply: an expected chapter | 4/5 |
| pick precision: picks that are an expected or a fair chapter | 38/54 (70%) |
| nothing fits: nothing shown | 2/2 |
| **quotes shown that aren't in their chapter** | **0** |

| time (warm cache, from sending the request) | median | slowest |
|---|---|---|
| decision | 1.23 s | |
| **first verified pick** | **1.56 s** | 2.61 s |
| the question with its choices | 2.37 s | |
| whole answer | 2.28 s | |
| first call on a new shelf (writes the cache) | 2.3–3.9 s | |

For comparison, today's literal search finds an expected chapter for 2 of the 37 searches, and the word
match alone for 30 of 37 (3 of 7 vague needs).

- **Time to first pick is at the 1.5 s target, just over it.** Most of it is the model's time to first
  token. To go lower:
  - shorten the prompt
  - fire the request on a typing pause rather than on Enter
  - let the shelf react to the word match and the decision while the first pick is coming
- **Decisions.** The one miss: "how do I get people to take me seriously when I'm the youngest in the room"
  was answered, not asked; its picks were reasonable. Questions are short ("Behind on what, mostly?",
  "Tired from what, mostly?") and their choices name what the shelf holds. Across different worries the
  choices repeat a little ("My research isn't working" turns up often). That's worth watching with a real
  shelf, since the sample shelf has one research book.
- **Precision is the weak spot.** Clear needs always get the right chapter first, but a second or third
  pick is sometimes a stretch (a fire-drill chapter for failing experiments). The prompt now says to give 1
  or 2 strong picks rather than fill 3. That helped (from 41/65 to 38/54). The eval's lists of fair chapters
  are also strict.
- **Picks dropped by the checks:** about 37 a run. In a sample I checked, every one was a second chapter of
  a book already picked, which is the check doing its job. The better chapter of that book is kept.

## Cost

- **A search costs about $0.0003:** the 16k-token shelf read from the cache, about 50 fresh tokens and about
  200 output tokens.
- **Asking adds a second call** of the same size. A cache write, the first search after any book is saved,
  costs about $0.002. A cached answer is free.
- **Spend:** all of this work used 286 Librarian calls, $0.09 by the usage ledger. The final eval run was
  45 calls, $0.014.

## Recommended API and events

**As the member types** (no AI, every keystroke after a short debounce):

```
GET /discovery/words?q=pre%20med            signed in
200 {"book_ids": ["…", "…"]}                at most 6, best first
```

**When they pause or press Enter**, and again after a choice:

```
POST /discovery/librarian                   signed in
{"need": "I want to start a company"}                                   first call
{"need": "…", "question": "Start what?", "reply": "Still an idea…"}     after the one question
200 text/event-stream
```

Server-sent events, in this order. Every `data` is JSON:

```
event: words      data: {"book_ids": ["…"]}                                   at once
event: decision   data: {"decision": "answer" | "ask" | "nothing"}            ~1.2 s
event: question   data: {"question": "Start what, and how far along are you?",
                         "options": [{"label": "Still an idea…", "book_ids": ["…"]}, …]}   ask only
event: pick       data: {"book_id", "chapter_id", "chapter_title", "sentence", "why"}      answer only, 1–3, each as checked
event: heading    data: {"heading": "These authors left the track you're on, or nearly did."}  answer or nothing
event: done       data: {"decision": "answer" | "ask" | "nothing"}            the decision as it turned out
```

- **Trust `done`, not `decision`.** An answer whose picks all fail the checks ends as "nothing", and so does
  a question with too few choices left. The UI should settle on `done`. If picks have already leaned out
  they stay, since every pick that arrives is already verified.
- **Picks carry ids, not cards.** The shelf is already on screen, so the client has every book's title,
  author and cover. A pick adds only the chapter, the quote and the why line.
- **Failures:** `done` carries "nothing", and the server logs the failure. The member sees the honest
  nothing, never an error.
- **Abort on new typing.** The client cancels the request when the member types again (AbortController),
  and the route stops reading the model's stream when the client disconnects, so an abandoned search stops
  costing.
- **Rate limit**, for example 30 Librarian calls an hour per member. A cached answer doesn't count.
- **Typed client.** `EventSource` can't POST, so the client reads the response body as a stream (a small
  reader in `web/src/api/`). For `schema.ts` to type the events, the route can declare a union of the event
  models as its 200 response, which FastAPI puts in the OpenAPI schema. Then no event type is written by
  hand.
- The route wraps `ask.cached_librarian(database, claude, shelf, need, asker_id=user["_id"], question=…,
  reply=…)` and writes each event as SSE, dropping `rejected` and `failed` from `done`. It reads the shelf
  through `books.service.list_shelf`, which the discovery feature already uses.

## The free demo path (`--scripted-ai`)

`ScriptedClaude` answers the `discovery/ask` prompt from the sample shelf and streams its reply in small
pieces, so picks lean out one by one, about 0.6 s and then a quarter-second apart at the default delay.
- **"I want to start a company"** asks "Start what, and how far along are you?" with the study's three
  choices: The Quiet Founder, Money for Nonprofits, Small Town, Big Contracts. Each choice brings its book
  forward first.
- **"I feel behind" (or lost, stuck)** asks "Behind on what, mostly?".
- **Any other need** is answered from the word match, with real sentences from the chapters.
- **A need that matches nothing**, such as "deep sea diving certification", gets the honest "Nobody on the
  shelf has written about this yet."

For the Veale demo, the live model is better than the script and costs a fraction of a cent.

## When the shelf outgrows one call

The shelf costs about 800 tokens a book: 16k at 20 books. One cached call works up to about **150 books**
(about 120k tokens). At that size a search costs about $0.0012, and the time to the first pick grows with
the shelf, so measure it again at 100 books.

Past that, shortlist first: send the Librarian only the 40–60 most likely books. Get them from embeddings
and vector search, because the word match finds only 3 of 7 vague needs, so it is too weak a pre-filter on
its own. The prompt, the checks and the events stay the same. Embeddings aren't needed before then.

## The word match: a short recommendation

Keep `instant.py` in the app; don't use Atlas Search. Tests run on a local MongoDB, which has no Atlas
Search. At this size the in-app index builds in 10 ms and answers in 1 ms. Revisit at a few thousand books:
Atlas Search with `lucene.english`, `fuzzy` and a synonyms collection.

Its synonym list was written with the eval in view, so its scores are optimistic. Grow the list from real
searches that found nothing.
