# Trove design system

The look is **Manga screentone**: black ink on white paper, screentone dots for shade, one burst of
lines for emphasis, and one red for the one thing to do next. This file is the rulebook. The picture
of it is the **Design system** page of the design canvas (`docs/design/shelf/`, published at
https://claude.ai/artifact/33uQU8UKZ4gtxcv4ZNof1D). The code of it is
[`docs/design/system/tokens.css`](system/tokens.css).

Read this before you build or change any UI. Everything here sits beside the product rules in
`CLAUDE.md` and `docs/trove.md`, which come first.

## The one-minute version

- Ink (`--ink`) on paper (`--paper`). White (`--white`) is for things you can pick up: books, fields,
  bubbles, panels.
- **Red is the primary action, and the Librarian's pencil in the interview.** One red button per screen. Errors,
  success and selection are never red. The one exception (2026-11-19, Josef): the Librarian's handwriting and marks
  in the interview, inside the answer box only (the notebook is gone with direction A, 2026-12-07), are red, as thin
  line-work only, never a filled shape, button, tag or state. Never on a book: the handwritten sign-off under the
  title is gone (Josef, 2026-12-07). See Additions, "The interview, direction A".
- Three faces: **Barlow Condensed** (short caps labels), **Newsreader** (book titles, page titles, the
  Librarian's voice), **IBM Plex Sans** (everything you read to do a task).
- A small 5px corner radius (approved 2026-11-19, Folio); the search field and avatar are square; a rounded bubble only for speech.
- Shade is made of dots (tone) for cast shadows and diagonal cross-hatching on spines and under ledges (approved 2026-11-19, Folio), never a blur, a gradient or a glow.
- One focal point and one primary action per screen. Left-aligned.
- Every state is designed: rest, hover, pressed, focus, disabled, busy, error, empty.

## How strictly to follow it: fixed, default, free

A system is a set of decisions, not a cage. Each rule below belongs to one of three tiers.

**Fixed. Change only with a human's yes.** The identity. If these move, the product stops looking like itself.
Fixed isn't frozen: when one of these turns out to be a real limit, raise it with the human and record the change here.

- The palette and the red rule.
- The three faces and their jobs; caps only on short display-face labels.
- 5px corner radius; the search field and avatar are square; the bubble exception as above (Folio, approved 2026-11-19).
- Dot tone for shade; no blur, gradient or glow.
- The scrim lightens, never darkens (Josef, 2026-12-05): behind the reader, a sheet, the menu or a dialog, the page
  under it takes a paper wash at 76% with ink dots at 34% over it (`.scrim` in `tokens.css`).
- The book object: white, outlined, a dot shadow, title and full name only.
- Every product rule in `CLAUDE.md` (names, no counts or ratings, no cold messages, no performance features).

**Defaults. Follow them, or say why not in the PR.** Good answers we already found.

- The component recipes in `tokens.css` and on the canvas, with all their states.
- The screen pattern: top bar, then the Librarian's band, then shelves; 44px gutters.
- The spacing scale and the 48px (`--control`) and 44px (`--tap`) sizes.
- One focal point, one primary action.
- Specific copy: buttons say what they do; anything invented is marked as a placeholder.

**Free. Design it, then add it back.** Screens and parts we have not drawn yet: the interview, checkouts,
the meeting, settings, anything new.

1. Compose from the tokens and the existing recipes first.
2. If no recipe fits the task, design a new pattern. Keep to the tokens, the line language (2px / 3px
   ink) and one focal point.
3. Record it under **Additions** below, with the task it solves and a small snippet, so the next
   person reuses it rather than reinventing it.
4. A new idea earns its place by solving a real task, not by adding flavor.

If you are unsure whether something is fixed, ask the human (see "Product questions" in CONTRIBUTING.md).
Don't decide the identity in code.

## Tokens

Defined in `tokens.css`. In feature code use the variables, never raw values.

| Group | Tokens | Rule |
|---|---|---|
| Color | `--paper` `#FAFAF7`, `--paper-sunk` `#F0F0EB`, `--white`, `--ink` `#111`, `--ink-2` `#55554F`, `--ink-3` `#8C8C89`, `--rule` `#C9C9C6`, `--red` `#D42A27` (`--red-hover`, `--red-press`) | `--ink-3` is for disabled borders only, never text. `--rule` is text only on ink. |
| Context | `--fg`, `--bg`; wrap a dark region in `.dark` and every component follows | Dark regions are for the Librarian's band and the sign-in panel, not whole pages. |
| Type | `--font-display`, `--font-serif`, `--font-sans` | See the type roles below. No monospace in product UI. |
| Space | `--s-1`…`--s-8` = 4, 8, 12, 16, 24, 32, 44, 64px | Page gutter is `--s-7`. A value off the scale is a layout smell. |
| Line | `--line` 2px (controls, book outline), `--line-heavy` 3px (panels, bubbles, dialogs) | |
| Radius | `0` default; `--radius-pill`; `--radius-bubble` | See above. |
| Size | `--control` 48px, `--tap` 44px | Nothing you can press is smaller than `--tap`. |

Allowed text/ground pairs (WCAG AA): ink on paper 18:1; ink-2 on paper 7.2:1; white on red 5.0:1; paper on
ink 18:1; rule on ink 11.4:1.

### Type roles

| Role | Face | Size / line | Case |
|---|---|---|---|
| Page title | Newsreader 600, −0.015em | 48–54 / 1.02 | Sentence |
| Shelf name | Barlow Condensed 800, +0.04em | 30 / 1 | CAPS |
| Nav, buttons | Barlow Condensed 600–700, +0.10–0.14em | 17 / 1 | CAPS |
| Caption chip | Barlow Condensed 600, +0.14em | 14 | CAPS |
| Book title | Newsreader 600 | 13.5 shelf, 27 feature | Sentence |
| Book title on a strata cover (Josef, 2026-11-20; sizes 2026-11-21) | Barlow Condensed 800, +0.01em, line-height 0.92, set left | 29 on the 176 shelf book (78 on the 472 board cover, the same book scaled) | CAPS, no knockout; the full name right under it (10px gap), Barlow Condensed 700 13px caps +0.16em in the cover's ink, on a white knockout where the art rises into it. Watercolour covers (2026-11-23): the same type with no knockout, title and name in the art's cover ink, cream on a dark sky |
| Book author (full name) | Plex Sans 600, +0.12em, line-height 1.3 | 9.5 | CAPS, wraps to 4 lines |
| The Librarian's voice | Newsreader italic | 19–22 / 1.3 | Sentence |
| Body, labels | Plex Sans 400/600 | 15–16 / 1.5 | Sentence |
| Hint, secondary | Plex Sans 400, `--ink-2` | 14 | Sentence |

A sentence is never set in caps.

## Tone and texture

- `.tone-fine`, `.tone-mid`, `.tone-dense`: dot grounds. `.tone-fade` dissolves one. Tone is a ground and a
  shadow, **never behind running text**.
- `.burst`: fanned lines. **Once per screen, behind the Librarian's pick only**, inside `.dark`. With `.halo` behind the feature book.
- The book's shadow is offset dots. The shelf board is `.ledge`. There are no blur shadows anywhere.

## Components

All in `tokens.css`; see the canvas for every state. Markup is in the boards' source files.

- **Buttons:** `.button` + `.button-primary` (red), `.button-secondary` (ink outline), `.button-quiet`
  (text). Add `aria-busy="true"` while sending and `disabled` when unavailable. `React`: `web/src/ui/Button.tsx`
  keeps `variant="primary" | "secondary"` and gains `"quiet"`.
- **Fields:** `.field` with a `<label>`, an input / textarea / select, and an optional `.hint`. Error is
  `data-invalid="true"` on the field: a heavier border and a plain sentence with a "!" block. `.choice` for checkboxes and radios.
- **Navigation:** `.wordmark`, `.nav` (the four items Shelf, My book, Checkouts, Past meets; current page has
  `aria-current="page"`), `.search`, `.avatar`.
- **Content:** `.book` (+ `.book-lg`, `.book-sm`), `.shelf-head` + `.shelf-books` + `.ledge`, `.band` (the Librarian's
  feature), `.caption`, `.bubble`, `.contents` (dotted leaders), `.panel`.
- **Feedback:** `.message`, `.message-error`, `.empty`, `.dialog` on `.scrim`, `.skeleton`.

## Rules that are easy to break

- Buttons say what happens ("Ask to check out", "Save contact details"), never "Submit" or "Continue".
- A book shows its title and the author's full name. Never a headline, employer, genre, count, rating, badge or "popular" mark.
  A student's book and a VP's book are identical.
- Search is small and secondary. It is never the hero.
- Empty states are left-aligned with a dotted frame and one next step. No illustrations.
- A dialog only when the task cannot happen in place.
- Motion answers something the person did: hover, press, a page turn. Nothing animates on load or loops.
  120ms, no bounce. `prefers-reduced-motion` turns transitions off.
- Focus is a 3px ink ring (white on dark), always visible for keyboard use.
- Check new UI against [ai-tells.md](ai-tells.md): did a person choose this, or did a default?
- **The wordmark never moves between pages** (Josef, 2026-12-08). Every bar that carries it is `--bar-height` tall
  with `--bar-inline` side padding (`ui/styles.css`) and centres it: 80 / 36px at 1100 and up (the wordmark at x 36,
  y 18), 80 / 24px from 720, 56 / 16px on a phone (x 16, y 6). A bar that wraps to a second row keeps the first at
  that height. Don't give a bar its own height or padding, and draw a bar's rule as a shadow under it, not a border
  inside it, which would lift the wordmark by half a pixel. The one exception, by design: search on a phone swaps
  the word for the mark in the same place. The sign-in, join, verify and reset pages use the same place and size too
  (Josef, 2026-12-08: one position everywhere); the rest of their StartJoin/AuthUp bar is as approved.

## Before you call a screen done

1. Tokens only: no raw color, size, font or radius in feature code.
2. One focal point and one primary action.
3. Every state designed (rest, hover, pressed, focus, disabled, busy, error, empty).
4. 44px targets, allowed contrast pairs, visible focus, a text label on every control.
5. Product rules hold (names, no counts, no cold messages, no feed).
6. Copy is specific; invented copy is marked as placeholder.
7. Run it past `ai-tells.md`.
8. A new pattern? Add it to Additions below.

## Reference screens

On the canvas: **Reference screen · The shelf** (top bar, Librarian's band, shelves) and **Reference
screen · Sign in** (form screen). Copy their structure for new screens.

## Porting to the app

`tokens.css` is the source until it is merged into `web/src/ui/styles.css`. The `--color-*` and `--space-*`
variables the app already uses are aliased in it, so porting is a drop-in. The fonts ship with the app
(`web/src/ui/fonts/`: Google Fonts' own files, SIL OFL): Barlow Condensed 500–800, Newsreader 400–700 + italic, IBM
Plex Sans 400–600, Caveat 600. When `styles.css` carries
the tokens, this file stays the rulebook and `styles.css` the implementation.

## Handoff: build the shelf page (static, first screen)

**Build this:** Reference screen · The shelf, i.e. manga B2. Source of truth for pixels:
`docs/design/shelf/project/SysShelf.dc.html` (identical to `MangaB2.dc.html`); live at the canvas link above, page
"Design system", board "Reference screen · The shelf". Static for now: no click behavior, "Ask to check out" is
shown but inert (`aria-disabled` is not needed; just don't wire it). Books are white (cover art is undecided).
Seed 18+ sample books (title + full name only; titles are in the board) and let the shelves scroll.

**Setup.** Copy `docs/design/system/tokens.css` into `web/src/ui/styles.css` (the old `--color-*`/`--space-*` names are
aliased). Add to `index.html`:
`<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@500;600;700;800&family=Newsreader:ital,opsz,wght@0,6..72,400..700;1,6..72,400..500&family=IBM+Plex+Sans:wght@400;500;600&display=swap">`
(self-hosting the same three families is fine). Use the classes in `tokens.css` as written.

### Desktop (1440 reference; fluid down to 960)

Page ground `--paper`. Four stacked parts:

1. **Top bar**, 16px from top, 48px high, 36px side padding, `display:flex; align-items:center; gap:36px`:
   `.wordmark` ("Trove"), `.nav` (Shelf, My book, Checkouts, Past meets; Shelf has `aria-current="page"`),
   then right-aligned `.search` (placeholder "Search by topic", 230px) and `.avatar` (initial).
2. **Librarian's band** (`.band.dark`), starts 80px from top, 384px high, full width, slanted bottom edge. A 3px ink
   rule runs parallel 12px below the slant (`transform-origin:0 0; rotate(-atan(28/width))`). Inside:
   `.burst` (`--fx:82%; --fy:46%`, opacity .55) and `.halo` (476×476, left = bookLeft−120, top −40) behind the
   book; a left-to-right fade (`linear-gradient(90deg,#111 0,#111 44%,transparent 70%)`) over them so no line crosses
   the text; text column at left 44px: `.caption` "The Librarian recommends" (top 34px), page title 48px Newsreader
   (2 lines, 18px below caption), "by Hana" (Plex 600 13px, caps, `--rule`), the reason as `.voice` 22px with a
   4px white left rule and 18px padding (max 640px), then at bottom 48px a row with the primary button
   (`.button.button-primary`, label "Ask to check out", white 2px frame on dark) and the note "A thirty-minute
   video call" (display face 14px caps, `--rule`). The feature book (`.book.book-lg`, 236×344, rotated 3deg) sits at
   left = width−374px, top 18px.
3. **Shelf rows**: first row top 500px, second 780px (i.e. 36px under the band's rule, then 28px between rows); left/right
   gutter `--s-7` (44px). Each row: `.shelf-head` (`.shelf-name` + rule + "See all"), `.shelf-books` (flex, gap 28px),
   then `.ledge` that runs full-bleed to the page edge (margin `0 -44px 0 -8px`). Shelf names are placeholders
   ("Changing course", "Starting over").
4. Row of books overflows horizontally with `overflow-x:auto` and scroll-snap when there are more than fit (at 1440
   six to seven 176px books fit per row). Add 36px of space below the last ledge for its dot shadow.

**Book** (`.book` 176×257 on the shelf, `.book-lg` 236×344, `.book-sm` 92×136; the shelf book was 122×178 until
2026-11-21, when Josef chose the larger size so the cover art and its type read better; shelf gap 36px): white cover, 2px ink outline (3px on lg), a narrow hinge:
a 1.5px ink line 8px in from the left edge, with the cover's type starting 18px in (Josef, 2026-11-21: the old
hinge at 12px with type at 21px took too much of the cover), dot shadow offset 8px right and down, title Newsreader 600 13.5px (27px on lg) at top, full name Plex 600
9.5px caps at bottom. A long name wraps (also at a hyphen) and stops at 4 lines with an ellipsis, so a real full name is never cut (it was 3 until 2026-11-15, when long names hit the limit; Josef approved 4); "ALEXANDRA OKONKWO-BRENNAN" takes 3 lines on `.book` and `.book-sm`, 2 on `.book-lg` (measured in the app with the real fonts). Title and full name only; never a headline, employer, genre, count or badge. Make the book an `<a>`
(or `<button>`) with `aria-label="<Title>, by <Full name>"`, a focus ring and the hover lift (`translateY(-4px)`).

**Nav, shelf row and band** have no other states in this slice. Search is a text input styled as `.search`.

### Phone (proposed here; not drawn on the canvas yet)

Breakpoint: below 720px. Same parts, rearranged:

- Gutter 16px (`--s-4`). Top bar 56px: `.wordmark` at 22px, `.search` collapses to a 44px icon button, `.avatar` 36px.
- **Nav moves to a bottom tab bar**: fixed, 64px high, four equal items in the nav style at 14px, paper ground,
  3px ink top rule, the current item has a 3px ink bar on top. Each target at least 44px.
- **Band** stacks: caption, title (34px Newsreader), reason (`.voice` 18px), button full width (min-height 48px), and the
  feature book at `.book-lg` scaled to 168×244 placed below the button, left-aligned, no rotation. Keep the slanted
  edge (20px). Burst and halo stay, centered behind the book, opacity .45.
- **Shelf rows** keep `.shelf-head` (shelf name 24px) and scroll horizontally with scroll-snap; books 104×152 (use
  `.book-sm` proportions), gap 20px, the first book starts at the gutter, the next one peeks in. The ledge spans the full width.
- Page bottom padding 64px so the tab bar never covers the last ledge.

### Tablet (720–1099px)

Desktop layout with 24px gutters, the search shrinks to 180px, band title 40px, the feature book stays on the right
at width−300px, rows scroll horizontally.

## Handoff: the open book (book screen B)

**Approved by Josef, 2026-11-19.** Build this in place of the current `BookReader` look. Source of truth:
`docs/design/shelf/project/FreshReaderOpen.dc.html` (canvas page "Fresh directions", board "Book screen B · the book
opens"). **No art for now:** pages are plain `--paper`; the art inside the book and on the covers is still to be decided,
so leave the art layer out (keep a place for one image under each page's content).

- **Around the book.** The page keeps the shelf's top bar exactly as on the shelf. Below it the shelf stays in place at
  60% opacity under fine ink dots (`.9px` dots on a 5px grid, opacity .4); the opened book's place on the shelf stays
  empty. There is no other toolbar, backdrop or button outside the book.
- **The book.** Centred, 1180 × 724 at 1440 wide. One board in the book's cover colour (use `--ink` until covers are
  decided), radius 4, 8px larger than the pages all round; the spine shows as a 24px tab at head and foot of the
  gutter; one sheet of page edge (white, 1.5px ink) 6px proud of the pages. Two pages, each a flat plane 570 × 684,
  `--paper`, 2px ink outline (1px where they meet at the gutter), and a 36px strip of dot shade down the gutter.
  No curves, blur or stacked layers: each page is one plane that carries all of its own content.
- **Controls live in the book.** Left page head: "✕ Close the book" (Esc too). Right page head: page tabs
  Contents, 1, 2, … (the current one underlined). The lifted corner at the right page's foot turns forward;
  ← → and swipe turn too. No page numbers or turn links at the feet. No helper sentences anywhere.
- **Spread 1:** left, the title page: title (Newsreader 600, 42px), "by" full name (byline), blurb, then
  "Ask to check out" (`.button-primary`). Right, the contents: numbered rows (number, chapter title, one-line summary,
  ›), dotted rules, hover shades the row `--paper-sunk`.
- **Spread 2 (a chapter):** left, the contents again, compact (no summaries), the current chapter reversed in ink,
  and "Ask to check out" under the list. Right, the chapter: a large number (Barlow Condensed 800, 120px), the title
  (Newsreader 600, 38px), the summary (Newsreader 19px). **Never put Ask to check out under a chapter**: it would
  read as checking out that chapter.
- **Motion (Josef, 2026-11-19).** Clicking a book on the shelf is a 3D move: the view zooms in on that book where it
  stands, then the book opens up in 3D, the cover swinging about the spine, into the open spread. A page turn
  rotates a page plane about the spine in 3D (`transform-style: preserve-3d`, the content on the plane turns with
  it). Reduced motion swaps states with a short fade. Built and workshopped with Josef on 2026-11-21: see Additions,
  "The open book in motion", which replaces the zoom with the book itself flying forward.
- **Demo before anything is pushed.** Josef wants to see a working demo of the open and the turns first and will
  likely workshop them with the implementation session. Nothing of this screen goes to main until he has.
- **Removed:** "I have one like this" (sparks) is not on the book screen. `docs/trove.md` still lists sparks; that
  plan change is the orchestrator's.
- **Phone:** not drawn yet. Until it is, show one page at a time at full width with the same head controls.

## Additions

Patterns added after v1. Each entry: name, the task it solves, date, owner, snippet or link.

- **Covers on the boards are lettered as in the app**: each watercolour cover in its art's `coverInk` (cream on
  city, mesa and lighthouse at dusk), its name on the paint with no knockout; strata covers in ink on a white knockout.
- **Shorter labels on a phone** (2026-12-07, Josef): where a full label would wrap or crowd its row under 720px, the
  control shows a shorter one that keeps the meaning (`<span class="label-wide">Send answer</span><span
  class="label-phone">Send</span>`), and its `aria-label` keeps the full words. Desktop labels never change.
- **No words on the interview's floor** (2026-12-07, UI Design): every answer state keeps its controls in the answer
  box's sunk foot, which never moves. Listening happens inside the box (the words as they come), with Speak turned
  into Stop in its place (Josef, 2026-12-09). No "Listening…" or "This is what I heard" lines; the microphone's own
  news (it stopped, or failed) sits inside the box over the foot.
- **City, Program and Class year** (board `CwruFields`, approved by Josef 2026-12-09; `CwruDetailsFields` in
  `web/src/features/account/MemberContextFields.tsx`): three optional plain text fields in one row under the place
  chips, on the welcome before the interview and in Settings, City first. No "optional", no hints, no suggestions
  list; they stay when Not part of CWRU is ticked. Labels take their setting's style (the welcome card's small caps,
  Settings' 14px field labels). Class year takes four digits only. On a phone City runs the width and Program and
  Class year share the next line. The welcome's short-window step tightens the spectacles and headline a little more
  so Start stays on the first screen at 1280 × 720; `web/e2e/cwru-fields.mjs` checks it at 1440, 1280 × 720 and 390.
- **A shelf that comes and goes moves nothing** (Josef, 2026-12-09; `WishlistShelf.tsx`): the Wishlist, last in
  the library, fades in (280ms) as it arrives; going, it fades out (180ms) and then closes up its height and the space
  above it (420ms), so a page scrolled to its foot glides up rather than jumping. While a book is open nothing leaves:
  a book taken off keeps its place until the book is home. The space between shelves is each shelf's top margin, not
  the grid's gap, so a shelf can take its space with it. Reduced motion: it simply comes and goes.
- **A ribbon steps aside for the opening** (Josef, 2026-12-09; `Bookmarks.css`): a bookmarked cover's ribbon fades
  out in 90ms as its book opens and fades back in (260ms) once the book is home and closed, on shelves, search, the
  hero and the 3D book. `web/e2e/wishlist-motion.mjs` checks both.
- **A screen fits a short window in one order** (2026-12-08, Josef; search): a screen whose art stands on the bottom
  edge under a stack hanging from the header closes the stack up first (it moves toward the header and its type gets
  smaller), then makes the art smaller down to a set minimum, then drops the least needed words (a member's opening
  line, whose question the field's prompt already asks). Nothing overlaps on the way. Something placed over a layout,
  such as the spectacles, is placed by name and goes to its new place at once when the window changes. Search's
  numbers and checks: `docs/design/smart-search.md`, "Fitting the window"; `web/src/features/discovery/search/fit.ts`.
- **Short windows** (2026-12-08, Josef: "books, spectacles and heading pile on top of each other when the books
  should get smaller"). Layouts switch by width (720, 960, 1100), but a window can be wide and short: a laptop
  window at 1024 × 640, a phone on its side at 844 × 390. Screens with large art scale it with the height too:
  - **The rule.** Where the design puts the main action on the first screen (the shelf hero's button, the
    interview's Start and Send, the reveal's Open my book, the done screen's buttons, the no-book card, an error
    page's ways out, the form on sign-in and join), it stays there on a short window, down to the height the
    screen's art allows (600px for the welcome and the reveal, 640px for the done screen, 500px for the rest),
    and the art gets smaller rather than pushing it down. Below that the page scrolls; nothing overlaps.
  - **How.** `max-height` media queries in steps (from `860px` down to `480px`), each taking sizes the
    screen's narrower layouts already use (the phone's spectacles, the tablet's `--k`), so a short window shows
    no new look. Only where the room depends on content (the answer box under a question of any length) is it
    measured, and then again on every resize and change (`useAnswerRoom`).
  - **Below 1100 and short, the reveal stands side by side**, the book beside its page of options as on a desktop,
    rather than stacked with the options a screen below.
  - **Documents scroll.** The review, My book's open book and the legal pages are reading pages at the reader's
    size; they are not scaled to fit (the legal head takes the phone's sizes on a short window).
  - **Anything placed by measuring** (a fixed overlay, a portal, a FLIP's start) measures again on resize, or
    measures at the moment it moves. The phone's ☰ menu closes when the window widens past the phone layout.
  - `web/e2e/resize.mjs` (`npm --prefix web run test:resize`) walks every page through eight windows live, in
    Chrome and WebKit, and checks overlaps, clipping, the first screen, and that a live resize lands where a fresh
    load does.

### Build handoff: the Librarian's new marks (canvas page "Interview, redesigned", board `LibMarks`; approved by Josef 2026-12-08; built 2026-12-08, client side: `Ink.tsx`, `shapes.ts` and `Librarian.css` in `web/src/features/interview/librarian/`)

The server already sends the moves `circle` and `question` (and `tick`); today the client draws circle as an
underline and question as a plain note (`DRAWN_AS` in `web/src/features/interview/apiInterviewClient.ts`). Draw
them as their own marks, in `Ink.tsx` / `Librarian.css`, in `--red` like every other mark.

**Dropped by Josef: no margin, no tick.**
- **Text keeps its ink inside its clip** (2026-12-08, Josef: a search placeholder's "g" and closing quote were cut,
  and the caret sat on the italic "A"; "make sure it doesn't" happen anywhere). Whatever clips text (a field, an
  ellipsis, a clamp, a scrolling row, a cover) leaves room inside the clip for what letters draw outside their line: an
  accent over a capital (Č), descenders, an italic's lean, a T's arm.
  - **How.** Room is inner: padding (or, in a field, line height: a field clips its text to its line) with the same
    negative margin outside, so nothing moves on screen. Never smaller type. `0.2em` and `3px` cover a line of text;
    a field's line is at least 1.4 of its size.
  - **Placeholders** start where the caret stands or right of it: an italic placeholder never leans left of the caret.
  - **Checked by** `web/e2e/text-ink.mjs`: every field (with a probe "Mensah Č “gyj”") and every clipping box (as it
    is and with "Čgj" in front of its words) on every page, in Chrome and WebKit at the resize walk's windows.
- **A cover's title is set whole** (Josef, 2026-12-09). A title whose longest word is wider than the cover's measure
  ("TRANSLATING" in "Translating for My Parents") gets smaller type, just enough for that word to fit, measured on the
  real font in the cover's own type; every other title is exactly as it was. Words never break or hyphenate. The fit is
  a ratio of the cover's type, so it holds wherever a lettered cover is drawn (`web/src/ui/CoverTitle.tsx`, used by
  every `.book-title`), and `api/trove/books/covers.py` draws the emails' covers the same way. `text-ink.mjs` renames
  every book "Translating for My Parents" and checks each word lies whole inside its title at every window.
- **A question is one view** (2026-12-08, Josef). The question, the answer box and its foot stay on one screen however
  long the answer:
  - **The box grows, easing** (220ms), with the words, as tall as the page's own rules make it, until the page would no
    longer fit the window (the visual viewport, so above a phone's keys); from there the words scroll inside the box.
    It is never smaller than its least height (a short window keeps the "Short windows" rule: Send on the first
    screen, the page scrolling below that). A box the layout makes taller than its words (a phone's, which runs down to
    the foot of the screen) is left to that layout. `useCappedBox.ts` in `web/src/features/interview/librarian/`.
  - **The ink scrolls with the words**: the marks, notes and the Librarian's own line are inside the scrolling box,
    and a note over the first line has the line's opened room inside it, never cut.
  - **The words are followed**: new words (typed or dictated) keep the end in view, at once, a line at a time, as a
    textarea does. A member who has scrolled up to read is left where they are until they come back to the end.
  - **Nothing hops**: no scroll runs on into the page (`overscroll-behavior: contain`), the browser's scroll anchoring
    is off, the box's scroll never drops back, the spectacles never move, and the foot only eases. On a phone the
    listening foot's waveform row eases open (320ms) as dictation starts.
  - `web/e2e/librarian-ink.mjs` (`npm --prefix web run test:librarian-ink`) records every painted frame of a long
    answer, typed and dictated, in Chrome and WebKit at 1440 × 900 and 390 × 664, with reduced motion as the exception
    to easing, and checks all of this and the ink (notes apart and nearer their own line, loops clear of their
    neighbours). The resize walk (`resize.mjs`) checks the other windows.
- **No margin.** A question is never written in a side column, and the answer field never narrows to make room
  for one. Narrowing would reflow every line of the answer. A question goes above its words, like any note.
- **No tick.** No checkmark, and no idea of checking a question off when it's answered. Stop sending `tick` from
  the server (remove it from the move list and the prompt's toolbox); until then the client keeps drawing it as a
  plain note. A note that says a question got answered ("there it is. the kids asked") is just a note.

**Circle** (`circle`)
- One loop around the marked words, drawn as a pen would: an ellipse around the words' line box, 7px wider than
  the words on each side and 7px taller above and below, stroke 2.1px, round caps.
- Slightly irregular: the radius wobbles about 2.5% and grows about 3% along the stroke, so the end runs about
  22° past its start, outside it. The whole loop is turned -0.6deg. It may graze the letters on either side; it
  never cuts the circled words.
- Measure only the text line (the words' line box, not the opened `.lib-at` box, which includes the line above).
  Circles are short phrases; if one wraps, draw one loop per line.
- With a note, the note sits above as today. Without one, it's just the loop, and no line opens.
- Writing in: the stroke draws along its path in 0.4s (`stroke-dashoffset`), same easing as `lib-draw`.

**Question** (`question`)
- The question is written above its words exactly like a note (same hand, size, place and opened line).
- Under the words: a row of red dots, 3px across on a 6px pitch, where the underline sits (3px under the
  baseline). The dots are what make it a question rather than a note. Whole dots only: the row ends on the last
  whole dot that fits.
- Writing in: the dots appear left to right in 0.3s (`lib-draw`'s clip), then the question is written.
- Same on desktop and phone.

**Aside on a whole sentence** (a `note` whose anchor is a whole sentence)
- The note sits above the sentence's first words; nothing is drawn under the sentence.
- **Fix needed for this:** today a note opens its line by making the marked words an inline-block
  (`.lib-at[data-open] {display:inline-block; max-width:100%}`). When the words run past one line, the text
  breaks around the block (a line ends early before it). Open only the line above the **first** line of the
  marked words, and leave the words inline. Long question anchors need the same.

**Unchanged:** strike, underline and note as today; with no note, a mark is just its stroke. The highlighter (the
one fill, red at 20%, résumé-speak and long pastes with "in your own words?") stays as it is. An aside never uses
the fill.

**While dictating** (with the approved `DictateInline2` foot)
- Marks land only on settled words: typed words, and dictated words the browser has settled. Interim words
  (`--ink-2`) are never marked, and no line opens inside them. A mark whose anchor isn't in the settled text yet
  waits until it is.

**As built**
- The opened line: an empty inline `::before` at the start of the marked words, `line-height: 1lh` growing to
  `1lh + var(--lib-open)` on `vertical-align: bottom`, so only the line their first words sit on grows, upward. The
  words stay inline, and no line break moves when a line opens (checked in Chrome and WebKit at 1440 and 390).
- The circle's loop (2026-12-08, Josef: tight, flat, one line) is a flat oval, a superellipse of power 3, 5px clear of
  the words at the sides and 3px over and under their line box, so it stays in the line's own leading and never
  reaches the lines above and below; on a long phrase it is a little taller, so the corners of its letters stay inside
  it. It goes round one line only: a circle round more than four words, or round words that wrap, is drawn as a
  highlight (`drawnMove` in `shapes.ts`).
- **A note sits nearer its own line than the line above** (Josef, 2026-12-08), measured on the ink: the line opens
  34px (`--lib-open`), the note sinks 3px (2px on a phone) into the room over its words' capitals
  (`--lib-note-sink`), and it leans -0.8 to -2.2 degrees about its middle, so neither end comes near the line above
  (it leaned -1 to -4 about its left end, which lifted a long note's end up against that line). A circled line opens
  8px more and its note sits over the loop. Measured from the note's ink to its words' ink and to the ink of the line
  above, across strike, underline, circle, question, highlight and aside, with and without descenders, first line,
  consecutive lines, a wrapped anchor and three notes on one line: 2.5 to 10px below and 18 to 43px above, in Chrome
  and WebKit at 1440 and 390 (it was 0.5 to 13.5 below and 0.5 to 25.7 above, closer above than below in a third of
  the cases). Lines with no note keep their spacing.
- **Notes never overlap.** Over one line, in reading order, each goes where its words are, moved right past the note
  before it (14px clear) or left to stay on the page; one that still can't fit waits, unwritten, until there is room,
  its mark drawn meanwhile.
- **A question is underlined as any underline is** (Josef, 2026-12-08): the pen's own red underline, its question
  written above, in place of the row of dots, because "the dotted underline kind of reads like autocorrect instead of
  it actually underlying stuff". The dots above ("Under the words: a row of red dots") are gone.
- **The caret on an opened line is as tall as an ordinary line's.** Safari (and every browser on an iPhone) draws the
  caret as tall as the line box, which on an opened line takes in the note's room (64px). There the field hides it
  (`caret-color: transparent`) and draws its own at the field's line height where the words are (`.lib-caret`,
  AnswerText.tsx); Chrome's caret is already the words' height. The words stay inline: no line break moves.
- A marked phrase's element never leaves the page while the answer changes (AnswerText's `render` replaces only the
  words around the marks): an element taken out and put back loses the easing of its opening line, which then snapped
  open by up to 76px a word while dictating.
- While dictating, a mark on words still being heard isn't drawn and opens no line until they settle (AnswerPanel's
  `.lib-live` span, from the DictateInline2 build).
- Still to do on the server: stop sending `tick` (the move list and the prompt's toolbox). Until then it is drawn as
  a plain note.
- The drawn and resting hand are the same weight and place (Josef, 2026-12-08: the line "becomes all thicker at once"
  when it finished writing). macOS thickened the resting text past Caveat's outline, so the hand is rendered
  `-webkit-font-smoothing: antialiased`, at its outline like the drawn letters. Each drawn letter is an SVG over the
  letter itself, which holds its place unseen, so the line is laid out as the text is; as the pen leaves a letter the
  text takes over. The last frame of writing and the resting line differ in no pixel of the hand in Chrome and WebKit at 1440
  and 390 (was 2,600 to 5,300 changed pixels, 4 to 5% less ink, and the note up to 1.5px off).

### Build handoff: speaking writes into the answer (canvas page "Interview, redesigned", board `DictateInline2`, version 1 "The waveform in the foot"; approved by Josef 2026-12-08; built 2026-12-08, `AnswerPanel.tsx` and `Waveform.tsx` in `web/src/features/interview/`)

Replaces the listening state in `web/src/features/interview/AnswerPanel.tsx` (the `mode === "recording"` branches,
`.iv-rec`, `.iv-ring`, `.iv-live`). Today, Speak swaps the answer for a 150px microphone, and the words already typed
disappear until Stop. Now the answer field stays as it is, and what's said is written into it.

**The answer while listening**
- The field (`LibrarianField` / the textarea) stays mounted and visible, with everything typed before Speak.
- Heard words are added after the typed text, in the same paragraph, joined with one space. They start a new
  paragraph only if the typed text already ended in a line break. They always go on at the **end**, wherever the
  caret is (Josef, 2026-12-08, replacing "at the caret"): while dictating, the member can click back into earlier
  text and fix it, in a pause or mid-sentence, and what's heard next still lands at the end. An edit before the words
  being heard leaves them coming; an edit into them makes the words heard so far the member's, and the words heard
  after them go on at the end.
- Settled words are `--ink`, like typed text. Words still being heard (interim results) are `--ink-2` until the
  browser settles them.
- The caret sits after the last word, as when typing, until the member moves it. Nothing else goes inside the field:
  no microphone.
- Dictation stays on until Stop. The browser ending recognition by itself (Chrome after a few seconds'
  silence, Safari sooner) starts it again quietly, keeping every word; only a recognizer that ends as soon as it
  starts, seven times running, gets "The microphone stopped". Leaving the tab or window pauses listening, and coming
  back picks it up again.
- A note's opened line stays open while words stream in below it: the field keeps each marked phrase's element
  across the words being added, so its line never closes and eases open again.
- The draft keeps saving while listening, as today.

**The foot while listening** (Josef 2026-12-09: no Cancel; Speak toggles to Stop), left to right:
- **Speak becomes Stop:** the same button in the same place (`button-secondary`, never red), its microphone and
  "Speak" turned into a filled square and "Stop", at one width either way (both labels share one grid cell, the
  other hidden), so nothing beside it moves. Press it again to stop. Focus stays on it. A visually hidden
  `role="status"` says "Listening".
- **The waveform** (below), filling the space between Stop and Send, 12px from each.
- **Send answer** where it always is, disabled until Stop (the last words are still on their way).
- No Cancel, and no separate microphone square: dictated words are never thrown away by a button; the member edits
  them like any words ("I don't want a cancel button that loses all my dictated stuff").
- **Phone (≤719px):** the waveform takes its own full-width row at the top of the foot (34px tall, 10px above the
  buttons), easing open; Stop and Send sit under it, where Speak and Send were.

**The waveform: whole dots in columns** (Josef: a set number of dots in each column, never smooth peaks or cut
dots)
- Columns on a 6px pitch. Each dot is a full circle 3.2px across in `--ink` (the screentone dot), on a 6px vertical
  pitch.
- Each column is a **whole number of dots**, stacked symmetrically on the foot's centre line: 1, 3, 5, 7… up to
  the most that fit the height (7 at 48px, 5 in the phone row). Loudness maps to a dot count, rounded. Never draw
  a column by height, never clip or scale a dot, and never use a mask that slices through dots.
- Silence is one dot per column: a single dotted line.
- It moves right to left: every 60ms a new column enters at the right with the current loudness, and the rest
  shift one column left.
- The ends fade by **column opacity**: the outer 14% of columns on each side step down to 0, with every dot in a
  column at the same opacity. No dot is ever cut.
- Loudness comes from the microphone itself: a `getUserMedia` audio stream into a Web Audio `AnalyserNode` (RMS of
  the time-domain data), opened alongside the speech recognition and closed on Stop. If the stream
  can't be had, the waveform stays as the dotted line and dictation works as before.
- Reduced motion: no scrolling. The dotted line stays still, and the Stop button is the sign it's listening.

**After Stop**
- The words stay in the field as typed text, and the foot goes back to Speak, Saved and Send answer, as before
  anything was said.
- So "Record again" / "Again" and "Type instead" / "Type" go, along with the `transcript` mode's notes ("This is
  what I heard…"). The answer is always editable, and Speak again adds at the end.
- Every word heard stays; there is nothing that takes them out but the member's own editing.
- The microphone-stopped, no-words and error messages stay as they are (in `.lib-msgs`).

**Not changed**
- Without the Librarian card (`!librarian`), use the same field, foot and waveform rather than the old `.panel
  iv-rec`.

**As built**
- The Librarian reads only what it may (`looks.ts`): the typed text with the heard words that have stood for 3s
  (`hear`/`steady`). Its marks are moved past the words not yet steady, and the words still being heard are one
  `.lib-live` span in `--ink-2` that is never marked. The field can't be typed in while listening.
- The waveform is a canvas (`.iv-wave`, drawn in `color: var(--ink)`). Loudness: RMS in dB, -50 dB is one dot and
  -12 dB the most that fit.

### Build handoff: My book before your book, the Librarian in a box (canvas page "My book", board `MyBookNoBook`; approved by Josef 2026-12-08; built 2026-12-08, `NoBookYet` in `web/src/features/book/MyBookPage.tsx`)

Replaces the dashed `.empty` box in `NoBookYet` (`web/src/features/book/MyBookPage.tsx`) on every stage before there is
a book. It is the checkout gate's form (`OwnBookGate` in `features/checkouts/Start.tsx`, the `st-blocked` block), set
in a box like Settings' so the page doesn't look empty. Settings stay under it, as in the `Profile` handoff.

**The box**
- Same as Settings' card (`.pf-card` on the board): `--white` face, `--line-heavy` `--ink` border, `--r` radius, no
  shadow, the same width as the Settings card, 40px under the "My book" title.
- Inside, everything centred: padding 56px 40px 64px (phone 36px 20px 24px).
- No "On the shelf" switch next to the title until there is a book.

**Inside, top to bottom** (the checkout gate's sizes)
- The spectacles, `LibrarianRig` with `floor`, 190px wide (phone 130px).
- "The Librarian": `--font-display` 700 13px, .24em, uppercase, `--ink-2`, 4px under the spectacles.
- The line: `--font-serif` 600 34px/1.12 (phone 26px), -.02em, `--ink`, balanced, max 600px, **28px** under
  "The Librarian" (phone 22px). The old 16px was too tight.
- The sentence: `--font-sans` 17px/1.45, `--ink-2`, balanced, max 460px, 12px under the line; 28px under
  "The Librarian" when there is no line.
- One `button button-primary`, 28px under; full width on a phone.
- The words are the Librarian's, so the spectacles sit over them (they're its first-person lines).

**Stages**

| Stage | Spectacles | Line | Sentence | Button (to `/interview`) |
|---|---|---|---|---|
| Not started | `curious` | Your book isn't written yet. | About ten minutes with me. Nobody sees it until you put it on the shelf. | Start the interview |
| `interviewing` | `curious` | Your interview is in progress. | Everything you've said so far is saved. | Continue the interview |
| `titles` | `curious` | Your three titles are ready. | Pick one and I'll write your book. | See your titles |
| `writingTitles` | `write` | none (Josef, 2026-12-07) | Everything you've said is saved. | none |
| `writingBook` | `write` | I'm writing your book. | Everything you've said is saved. | none |

- The busy stages keep `aria-busy="true"` on the box. Their spectacles are `write`, per "Not here" in the loading
  handoff (the board's caption says "Reading"; `write` is right).
- Only one pair of spectacles on screen: if the page's own Librarian block (`mb-lib`) would show before a book, hide it.

### Build handoff: the phone recommendation, a round dot glow (canvas page "The shelf · phone hero", board `HeroNoRays`, third phone; approved by Josef 2026-12-08; built 2026-12-08)

Phone only (`@media (max-width: 719px)` in `features/discovery/ShelfPage.css`). **Desktop and tablet keep the streaks
and the banner's dot shadow exactly as they are.**
- **Gone on a phone:** the white streaks behind the book (`.feature-rays` and its `.burst`), and the banner's dot
  shadow (`.feature::before`).
- **New:** white dots in a soft circle behind the book, under the cover and above the black.
  - Dots: `radial-gradient(circle, #fff 1.7px, transparent 2.1px)` on a 7px grid (the floor's dots, in white).
  - Opacity .5.
  - The circle is centred on the cover, with a radius of 0.95 × the cover's height. It is masked with
    `radial-gradient(closest-side, #000 35%, transparent)`, so it is full strength near the book and gone at its rim.
  - It is clipped to the banner's own rounded edges, not to a box.
- **Words never sit on dots.** On the board the faintest outer dots just reach the end of the quote's first line and
  the title's right edge. Shrink the radius, or stop the fade a gap short of the words using the measured
  `--words-end` / `--words-below` the streaks use, so the dots are gone before any word. Keep the glow as big as
  that allows.

### Wishlist: the ribbon and the button (Josef, 2026-12-09, board ReadingList; built 2026-12-09)

Named **Wishlist** (Josef, later on 2026-12-09; built first as Bookmarks, and the code, the `bookmarks` collection and
the `/bookmark` routes keep that name). Only these pieces were approved; the board's other drawings are not a spec
(decisions.md, 2026-12-09).
- **The ribbon** (`BookRibbon`, `discovery/Bookmarks.css`): a wishlisted book's cover carries a white ribbon outlined
  in ink all round, notch included, standing out of its top edge at the right: 24 x 36 on a 198px cover, its top 17px
  above, its right edge 23px in, as fractions of the book's width so it scales with every cover. Drawn by the cover's
  own components (`BookObject`, the 3D `HeroBook`), inside the swinging board so it rises with it; only the member
  sees it; never interactive. The book's name adds ", on your wishlist".
- **The button** (`BookmarkButton`): in the open book, a square the height of Ask to check out (48px), right beside
  it, 2px ink border, white, the app radius; the ribbon icon outlined, filled ink once on the wishlist; aria-pressed,
  named Wishlist, a tip (Wishlist / On your wishlist) on hover and key focus; sunk paper on hover. The only place to
  add a book or take it off. Not on the member's own book, not for a visitor, never red.
- **The Wishlist shelf**: the library's last shelf, the existing shelf row, newest first, only while it holds a book.
  No tab, page or count.
- **A book that can't be checked out** (unclaimed, or a sample: `can_check_out` false; approved by Josef 2026-12-09):
  no red button and no greyed Ask to check out. The Wishlist stands alone with its word: the ribbon icon and
  "Wishlist" in the buttons' display caps, white, 2px ink border, the buttons' height (48px), the full width on a
  phone as Ask is (`.bookmark-worded`). It adds to and takes off the same list. A visitor sees no button there at all.
  Nothing is ever sent to anyone.
- `web/e2e/bookmarks.mjs`: the button, the ribbon and the shelf, desktop and phone, Chrome and WebKit.

### The recommended book in 3D on a wide screen (Josef, 2026-12-09; built 2026-12-09)

Desktop and tablet only (720px and wider). **The phone's flat book and its round dot glow are unchanged.**
- The book in the shelf's "The Librarian recommends" hero is the search pick's 3D book (`HeroBook` in
  `web/src/features/discovery/search/HeroBook.tsx`, the same component, not a copy): at its rest, yawed 24°, as wide
  as the flat book it replaces (176 × 1.08 = 190px; 144px in a short window), centred where it was, so the rays, the
  layout and the words stay exactly as they were. It arrives with the hero's own fade and doesn't turn as it comes.
- Clicking it (or Ask to check out) opens the book as search does: the book turns square to the screen
  (`settleFlat`), and the book screen's flight starts from its flat cover; once the book is closed it turns back to its
  rest. It stays in its place under the open book, as in search. Its whole face is one button, named for the book.
- `web/e2e/book-open.mjs`, "recommended book": the 3D book at 1440, the flat one at 390, and the book screen's cover
  lands on it within 1px in Chrome and WebKit.

### The 3D book and search's motion, polished (Josef, 2026-12-09; built 2026-12-09)

- **The 3D book turns to face you on hover** (the shelf's recommended book, search's book up top; the shelf's on key
  focus too): square to the screen in 380ms `cubic-bezier(0.45, 0.05, 0.25, 1)`, back to its rest yaw in 300ms
  `cubic-bezier(0.45, 0, 0.55, 1)`, the other books' hover timings (`search/HeroBook.css`). A click opens it straight
  from the front; with no hover (touch, keys) the click turns it first, over the part of the turn left, on the same
  ease. Closed again, it eases back to its rest, or stays facing under the pointer. Search's book opens on a click too.
- **The open starts from the cropped cover.** A 3D front shows its art cropped where the painting runs round the
  spine; the book screen's flying cover starts with exactly that crop and eases out to the whole cover as it flies
  (`discovery/coverCrop.ts`, desktop and phone). `book-open.mjs` checks the art within 1px in the first frame.
- **A swap in search** (a row book chosen, or a step): the row book slides up out of the row and dissolves, the book
  that was up slides down and dissolves, each 240ms `cubic-bezier(0.3, 0, 0.2, 1)`, while the new book turns in as
  before (`Stage.tsx`, `SWAP_OUT_MS`).
- **The spectacles' trips between marks** (into the mark by a book's words, up to the field's end and back): one
  eased glide, size and place in one transform, 640ms plus up to 180 by distance, `cubic-bezier(0.45, 0.05, 0.25, 1)`.
  Into a book's mark the path is a smooth curve that comes in level from the left, never a corner (`Specs.tsx`).

### Build handoff: shelf books an eighth bigger (canvas page "The shelf · scale", board `ShelfScale`, row A; approved by Josef 2026-12-08; built 2026-12-08)

Every book on a shelf row grows by 1.125: art, lettering, spine, crease and padding together, since they all scale
by `--bs` (`ui/styles.css`, the lettered book).
- **Desktop:** `--bs: 1.125` on shelf books, so 198 × 289 (was 176 × 257).
- **Phone (≤719px):** `--bs: 0.7926` (0.7045 × 1.125), so 139 × 204 (was 124 × 181).
- **Where:** every row of books that opens the book screen: the main shelf (`.shelf-row .shelf-books > .book`), the
  search shelf, "past meets" and any other shelf row. Gaps between books stay as they are.
- **Unchanged:** the hero's featured cover, the front-desk blocks' small covers, the reader's book, the studio and the
  reveal.
- The bay (ShelfShadow) and its dot tone already follow the books' measured size; check they still line up.
- The hover handoff (board `BookHover`, row C) gives its lengths for a 150px book. Scale them with the book (the
  hinge sits at 11/150 of the width, the spine copy at 12.5/150). Built: `.book-rise` takes them from `--bs`.

### Build handoff: the Trove brand, manga lettering (canvas page "Brand", board `Brand`; approved by Josef 2026-12-05; not built yet)

The new logo and marketing identity. They replace the tilted ink square and the Barlow caps wordmark.

**Files**
- `docs/design/brand/assets/`: the SVGs to ship, with the colour tokens already resolved.
- `docs/design/brand/source/`: what generates them. Run `uv run --no-project --with shapely python export.py`
  there to regenerate the SVGs.
  - `lettering.py` holds the letters and every rule below.
  - `extrude.py` holds the extrusion geometry.
- The board's HTML is in `docs/design/shelf/project/Brand.dc.html`.
- The reasons behind each choice are in `decisions.md` (2026-12-05, brand).

**The wordmark**
- **Letters:** TROVE drawn as paths, not typed. These are round 3's letter shapes, set at a 7-unit gap and leaning
  `skewX(-7)`.
- **Colour:** paper letters with one ink line of one weight (3.4 units on a 100-unit cap height).
- **Depth:** an open block extrusion down-right (6, 7 units before the lean).
  - Painted back to front: the back face, then the side faces that turn toward the viewer, then the front face.
  - Fold lines show only where a side turns at a sharp corner. Curves stay one surface.
  - The front face's outline sits outside the face, so sharp creases end in a clean point.
  - Each letter's depth tucks behind the next letter's face. There are no gaps or cuts.
- **Tone:** screentone (ink dots) rises from the foot on the front face only. The depth stays open paper.
- **On black:** a paper keyline wraps the letters and the depth as one silhouette.
- **Variants:**
  | Variant | Treatment | File |
  |---|---|---|
  | Hero, 60px tall and up | open depth, tone | `wordmark.svg`, `wordmark-on-ink.svg` |
  | Top bar, 44px tall | solid ink depth, tone on a coarser screen (pitch 9) so the dots stay dots | `wordmark-bar.svg` |
  | Footers and small uses, under 44px | solid ink depth, no tone | `wordmark-small.svg`, `wordmark-small-on-ink.svg` |

**The mark** (favicon, app icon, anywhere the word won't fit): the lettered T.
| Size | Treatment | File |
|---|---|---|
| 60px and up | open depth and tone | `mark.svg`, `mark-on-ink.svg` |
| 20–59px | solid ink depth, no tone | `mark-small.svg` |
| 16px | a plain solid leaning T | `favicon.svg` |

- **App icon:** a paper tile with `mark.svg`, or an ink tile with `mark-on-ink.svg`.

**Where it goes in the app**
- `web/public/favicon.svg`: replace it with `favicon.svg`.
- The `.wordmark` links:
  - in `web/src/ui/AppShell.tsx`, the top bar: `wordmark-bar.svg`;
  - in `web/src/features/auth/AuthLayout.tsx`: the hero or top-bar wordmark, matching its size;
  - in `web/src/features/interview/InterviewFrame.tsx` (both bars): `wordmark-bar.svg`.
  - Keep `aria-label="Trove home"` on each link.
- `web/src/ui/Loading.css`: the slow-load placeholder used the ink square. It becomes `mark.svg`.
- Use the SVGs as `<img>` or CSS backgrounds. Their pattern and mask ids aren't unique, so two inline copies on one
  page would clash.

**Marketing** (posters, square posts, stories)
- Ink panels with a real cover inside the Librarian's burst.
- Barlow 800 caps headlines, an italic serif line, and the wordmark on ink in the footer.
- Shown on the board: a poster at 420×594, a post at 400×400 and a story at 300×534. The copy says only what Trove
  does.
- The burst is drawn as tapered vector wedges (`burst()` in `lettering.py`; `burst-poster.svg` is the poster's),
  never a `repeating-conic-gradient`. A conic gradient breaks into dashes when scaled down, and the wedges stay
  smooth.
  - Each wedge starts at its own radius, so the centre opens as a soft tunnel.
  - There are 50 to 56 wedges at 78% white, fading out before the headline.

**Rules**
- The brand is ink only. Red stays the one action and never appears in the logo.
- Don't re-type the wordmark in a font, and don't add a blur or a shadow to it.
- The shelf hero bursts in the approved mocks still use the conic gradient. They can move to wedges if the same
  pixelation shows on screen.

### Build handoff: Trove on a phone and desktop (approved by Josef 2026-12-05; not built yet)

Josef approved everything on canvas page "Trove on a phone" on 2026-12-05, and it is ready to build:
- the boards MobileRedesign, DesktopFromPhone and ShelfBlocks;
- the lighter scrim.

The specs are the three entries below this one ("Shelf blocks", "Desktop, from the phone redesign" and "Trove on a
phone"), plus the fixed-tier scrim rule. The boards' HTML is in `docs/design/shelf/project/`, and the decisions,
newest first, are in `decisions.md` (2026-12-05).

What to build, by area:

1. **The scrim, sitewide** (fixed tier, `tokens.css` `.scrim`).
   - Behind the reader, sheets, the phone menu and dialogs: a paper wash at 76% with ink dots at 34% over it.
   - It replaces the darker dot shade and the 94% ink backdrop. Never blur.
2. **The shelf's first screen** (`web/src/features/discovery/ShelfPage.*`, `FrontDesk.tsx`).
   - Desktop: the 300px hero with the tunnel burst centred on the book.
   - Under the hero, the two approved blocks on one line, 92px tall: "Your book" with the cover on screentone and the
     square arrow, and "Your interview" with the tilted pen and a white "Continue the interview" button.
   - The shelf arrows stay at the right end of the rule.
   - Phone: the hero grid (words left, the 84px-tall cover right, no taller than the caption and title) with the bold
     streaks centred on the cover and fading by 76px. Then the reason with no rule above it, the full-width red button, the 76px "Your book" block, and the
     first shelf on the first screen.
   - Covers are lettered in their art's `coverInk` everywhere (no knockout on watercolour).
3. **The reader** (`BookReader.*`).
   - Desktop: "Ask to check out" under the left page's content, and peeled corners on both pages. The spread keeps
     today's spine tabs, inner rule and dot shade at the fold.
   - Phone, under 720px: the full-screen reader, the floating red button over every page with no bar, the pager that
     follows the finger, and the open motion and its close, as specified (cover reshapes to the page's exact
     rectangle, then swings). Chapter pages carry their text; see open question 1.
4. **My book** (`web/src/features/book/`).
   - The chapter text field grows with its content, on both widths.
   - Phone: one page at a time, with sticky tabs (Cover, Contents, 1…n, Back cover). The cover chooser is a bottom
     sheet.
5. **Messages** (`web/src/features/messaging/`).
   - Desktop chat: the sunk 380px rail with the book and the meeting, one 760px column opening at the newest message,
     and the composer pinned to the foot.
   - The composer field is the search field (44px, `--r`) on both widths.
   - Phone: a 62px header and the composer on the keyboard.
6. **The phone shell** (`web/src/ui/` app shell).
   - The top bar holds the wordmark, search and ☰. There is no tab bar.
   - The ☰ panel drops from the top over the scrim.
7. **Interview and join on a phone.**
   - The notebook peek, and the half sheet while the Librarian writes (`web/src/features/interview/`).
   - The sticky 132px mini cover while the member types their name (`web/src/features/auth/`).

Open, not decided by this approval:
1. **Chapter text for readers.** The boards show it. `trove.md` says title and summary only. This needs Josef's
   explicit yes before building the text.
2. **When each shelf block shows.** It depends on whether the member has a book and on the interview state
   (`useRecommendation` already knows `continue_interview`). This was not drawn for every state; ask before deciding.
3. **An interview block on the phone.** It is not drawn and was not decided; the phone shows "Your book" only.
4. **Sign in and join, unified** (board AuthUnify, canvas page "Sign in and join") is a separate page and is not part
   of this approval.

### Shelf blocks: "Your book" and "Your interview" (ShelfBlocks, 2026-12-05, Trove UI; approved by Josef 2026-12-05)

Canvas page "Trove on a phone", board ShelfBlocks. The two blocks under the shelf's hero, drawn from Trove's own parts.

- **Both blocks.**
  - Size and frame: white, a 2px ink line, `--r` radius, no shadow. 92px tall on desktop, 76px on a phone.
  - A screentone ground on the left: `--ink` dots (0.8px on a 5px grid), 300px wide (200px on a phone), masked from
    solid at 30% to clear at its right edge.
  - The graphic sits on the dots. The words sit on a white chip (4px 10px 4px 8px padding) so they never sit on dots.
  - The words are an eyebrow in display caps (12px, `.16em`, `--ink-2`) over a serif name (600, 22px; 18px on a
    phone).
- **Your book.**
  - The member's own cover at 42px wide (34px on a phone), with no lettering at that size and no spine line.
  - Eyebrow "Your book", the book's title.
  - The square 40px arrow button (2px ink, `--r`) at the right opens My book.
- **Your interview.**
  - A fountain-pen nib tilted 32°, drawn in the cover's own edge weight: about a 3px ink line, rounded joins.
  - The nib is a white body and a solid ink barrel with 3px rounded corners. Its one breather hole is a solid ink
    dot. No slit and no shoulder line (Josef: less detail).
  - Eyebrow "Waiting for you", name "Your interview".
  - A white secondary "Continue the interview" button at the right (red stays the hero's).

### Desktop, from the phone redesign (DesktopFromPhone, 2026-12-05, Trove UI; approved by Josef 2026-12-05)

Canvas page "Trove on a phone", board beside the phone one. These phone patterns also apply on desktop:

- **Chat layout on desktop** (at Josef's ask; refined at his second ask, 2026-12-05).
  - Under the nav, a 2px rule. A 380px rail in `--paper-sunk` on the left, right-ruled: back to Checkouts (display
    caps link), the cover (96px) beside "Checking out", the title and "by" the author; under a 2px rule, "Meeting",
    the time in serif, and "Change time".
  - The conversation sits in one 760px column, centred in the rest: an 84px header (the other member's initial in
    an ink square, their name in serif 23px, the book title in caps) over a 2px rule; the day as a thin `--rule`
    line with its date in the middle; bubbles at most 520px wide, opening at the newest.
  - The composer bar is pinned to the foot (88px, 2px rule above), on the same column: **the field is the search
    field** (44px, `--r` radius, white, 2px ink line, 15px sans) with Send (44px) beside it. The phone composer uses
    the same `--r` radius, not a pill.
- **Compact shelf hero.** The hero is 300px tall: the caption, title (Barlow 800, 46px), author, reason and the red
  button on the left; the 150px cover centred in the right 440px.
  - **The burst is a tunnel** (Josef, 2026-12-05: no sharp circle; closer to today's tunnel fade). Today's rays, a
    long one (.8°) and a short one (.5°) every 10°, converge on the book's centre (`calc(100% - 220px) 50%`). A
    radial mask fades them softly into a dark hole: transparent at 70px, full at 260px, held to 320px, gone by
    420px. So there is no hard ring round the book, and the rays fade out again before the words.
  - **Under it, the two approved shelf blocks on one line** (see "Shelf blocks" below), each half the width, 92px
    tall: "Your book" on the left and "Your interview" on the right. Red stays the hero's.
  - The shelf's arrows stay at the right end of its rule, as today.
  - The first shelf's covers sit fully above the fold at 1440×900.
- **Reader's button and corners as today.** "Ask to check out" sits under the content of the left page (the blurb,
  or the contents list). A peeled corner sits at the foot of the right page, and of the left page whenever there is
  a page to go back to.
  The spread keeps today's book: the 2px inner rule inside the board's edge, the spine's two tabs at the top and
  foot of the fold, and dot shade either side of the fold line.
- **Chapter page with its text.** Number (60px), title (30px), the summary as standfirst over a 2px rule, then the
  text at 16.5px/1.58. This is the same product question as on the phone.
- **Growing text field in My book.** The chapter text field grows to its content; the page scrolls.

Phone-only, not carried over:
- the ☰ menu (desktop keeps the nav row);
- the full-screen reader and the bottom sheet;
- the notebook peek;
- the sticky join cover.

### Trove on a phone (MobileRedesign, 2026-12-05, Trove UI; approved by Josef 2026-12-05)

From Quality's mobile audit (`docs/qa/mobile-audit.md`, C1, C2, M1–M3, M7, m2, m3). Canvas page "Trove on a phone".
On a phone, these patterns win over matching desktop ones.

- **Full-screen reader.** Under 720px an open book takes the whole screen. The app's top bar is hidden, and there is
  no inset card.
  - The top row (52px) has close (×, 44px), page marks and Contents. Page marks are 16×3px dashes in `--rule`; the
    current one is 26px wide in `--ink`.
  - The title page carries the cover's page art at its foot. The art clears to paper at the top, where the title sits,
    and its last 112px fade back to paper at the foot (Josef, 2026-12-06), so the paper Safari leaves under its
    floating toolbar (iOS 26) reads as a margin, not as the art cut off.
- **Floating check-out button.** "Ask to check out" floats over the foot of every reader page (Josef, 2026-12-05).
  It is a full-width red button, sitting on the art or the text, with no bar or rule under it.
  Text pages end 120px above the foot, so the last line clears it. It stays the screen's one red thing.
- **A menu at the top, no tab bar** (Josef, 2026-12-05). On a phone the top bar holds the wordmark, search and ☰
  (44px each); there is no tab bar.
  - ☰ drops a panel from under the status bar, with a 3px bottom rule, over a dot-tone shade. ☰ turns to ×.
  - The four places in Barlow 800, 27px caps, 58px rows. The current one has a 6px ink bar on its left and
    `--paper-sunk` behind it.
  - Under a 2px rule: the member (avatar and name), then Settings and Sign out in 17px sans.
- **The phone open.** About 0.7s in all, one unbroken motion (Josef, 2026-12-05: the turning lid must never be a
  different size from the page under it):
  - lift, 90ms;
  - fly and reshape, 240ms, `cubic-bezier(.25,.75,.25,1)`: the cover grows from the tapped cover's rectangle to the
    page's exact rectangle (edge to edge, under the status bar), while the shelf fades to paper. Left, top, width
    and height animate together; the art is re-cropped (object-fit cover, held at its foot), never stretched; the
    lettering is sized to the leaf's width;
  - the leaf swings 0 → −100° on the page's left edge (perspective 1400px, centred), 420ms,
    `cubic-bezier(.45,0,.2,1)`, starting 50ms before the reshape ends so nothing stops. A dot-tone layer on its face
    goes 0 → 70% as it turns from the light. The top row and the button come in over its last 200ms. The title
    page's scene sits where the cover's was.

  Closing runs this backwards: tap × or pull the page down past 120px, and it flies home to its slot in 360ms. With
  reduced motion, open, turn and close are each a 150ms cross-fade.
- **Pager.** A page follows the finger 1:1, and the pages slide with no curl.
  - Release past 33% of the width, or flick faster than 0.3px/ms, and the turn completes in 220ms. Otherwise the page
    springs back in 180ms.
  - A dot band (`--dots`, opacity .6, 12px) shades the seam.
  - A vertical scroll inside a page never turns it.
- **Chapter page.** Number (Barlow 800, 76px), title (serif 30px), the summary as an italic standfirst over a 2px
  rule, then the text in 18px/1.62 serif. The next chapter's title ends the page. Whether readers see the chapter
  text is a product question waiting for Josef.
- **My book, one page at a time.** Tabs: Cover, Contents, 1…n, Back cover, 46px.
  - When the page scrolls, the tabs stick under the status bar.
  - Text fields grow with their content and never scroll inside themselves.
  - The pen (a 44px round button) sits on the cover's lower-right corner.
- **Bottom sheet.** It rises from below with a 3px top rule, a 14px top radius and a 44×5 grab handle.
  - The page behind it gets the scrim: a paper wash with soft ink dots, lighter, never darker, never blur.
  - It closes on a tap on the shade, a drag down or ×.
  - The cover chooser is one: three columns of designs with the member's title lettered on each, the current one
    ringed (3px outline, 4px offset), the rest dimmed as in D2.
- **Compact shelf hero** (redrawn 2026-12-05). The hero is a grid: words on the left (`1fr`), the cover on the right
  (a 104px column). The words are the caption, title (26px) and author.
  - The cover is 58 x 84, its top level with the caption's, so it is no taller than the caption and a two-line title
    (Josef, 2026-12-06). The grid is as tall as the words, with no black gap under them.
  - Under both: the reason across the full width (no rule above it), then the full-width red button.
  - **Streaks** (Josef, 2026-12-05). Bold rays (2.4° every 10°) are centred on the cover's centre and drawn on the
    hero's whole black block, not boxed into a panel.
  - A radial mask keeps them full to 40px from the centre, at 35% by 58px, and gone by 76px. They show just past
    the cover's edges and never reach the words.
  - "Your book" is the approved shelf block (see "Shelf blocks" below) at 76px tall.
  - The phone has no interview block.
  - The first shelf (124px covers) shows on the first screen.
- **Chat layout.** A conversation opens at its newest message.
  - Header (62px): back, the other member's name, the book's title in caps on one line.
  - Bubbles have a 16px radius and a 2px ink border, with a 4px corner on the sender's side. Yours sit right on
    `--paper-sunk`, theirs left on white.
  - The composer (a field with the search field's `--r` radius, and a red Send) rides on the keyboard.
- **Sticky mini cover (join).** While the member types their name, the join band shrinks to the book alone (132px)
  on its ledge, held under the top bar, so the name letters onto the cover in view.
- **Notebook peek (interview).**
  - While the question is read, a peek docks to the screen's foot: the newest note in full, the one before it at
    .55.
  - While the keyboard is up, the peek steps aside.
  - After each Send, the notebook rises to half the screen (a bottom sheet) while the Librarian writes, about 2s,
    then settles.

### Build handoff: My book D2, the shelf's book opened to you (MyBookD2, approved by Josef 2026-11-23; built 2026-11-24, `web/src/features/book/`)

The task: write and look after your own book where readers see it. Source of truth for pixels:
`docs/design/shelf/project/MyBookD2.dc.html` (canvas page "My book", board "My book · D, the shelf's book"). It
replaces today's `MyBookPage` look and the "Editing your own book" entry below wherever they differ. The art
clips and their timings are in `ui/art/bookArt.ts` already.

**Page.** The shelf's top bar, unchanged. Content 1192px wide, padding 28px top, 96px bottom. A head row
(`display:flex; gap:18px; margin:12px 0 30px`): "My book" in Newsreader 600 48px, then the shelf switch at the far
right. No status caption beside the title: the switch says it.

**The shelf switch.** A `role="switch"` button, `aria-checked` true while the book is on the shelf; label "On the
shelf" in display caps 600 14px, `letter-spacing:.14em`, 12px gap, 44px tall target. The track is 52 x 28 with a
2px ink line on white; the knob 18 x 18 ink, 3px in from the left. On: track ink, knob white at the right. Turning it
off takes the book off the shelf at once (no dialog, no confirm line); turning it on puts it back. Phone: track
44 x 24, knob 14, label 12px.

**The book.** The reader's open book exactly (`BookReader.css`, "Handoff: the open book" above), at the same size
and in the same type, with the art behind the left page: 1180 x 724; pages 570 x 684 on `--paper`, 2px ink, 1px at
the gutter; page padding 84px 56px 0 64px (left), 84px 64px 0 56px (right); the 18px gutter dot shade. Heads:
the left page's is empty (there is nothing to close); the right page's holds the tabs Contents, 1, 2, …, Back cover
(display caps 14px, 40px tall, the current one with a 3px ink underline bar, others `--ink-2`). The lifted
corners turn pages as in the reader.

- **Fields by default, on one edge.** On your own copy the title, the back cover, and each chapter's title and text
  are fields from the start (no Edit, no pens per field): white, 2px ink line, no radius, `padding:7px 12px 9px`,
  in the type of what they hold (title Newsreader 600 42px, chapter title 600 38px, text Newsreader 17px/1.6),
  growing with their content (`field-sizing:content`). Focus: a 3px ink outline, 2px offset. The byline ("by <full
  name>", Plex 600 13px caps, `--ink-2`) sits 12px under the title field, 14px in. The left page starts at 64px
  when it holds fields.
- **Autosave.** Every field saves a moment after typing stops (about 600ms) and on blur. There is no Save, Cancel,
  Undo or "go back to the last version" anywhere on My book. A save that fails says so in one `.message` line under
  that field and keeps the text; it retries on the next pause.
- **Contents.** Rows as the reader's: number (display 700 22px), title (Newsreader 600 21px), `›`, and the one-line
  summary under the title (Plex 14px, `--ink-2`, clamped to two lines), `padding:16px 10px 16px 12px`, columns
  `40px 1fr 24px`. **No dotted rules between rows** and **no underline on hover**: hover only shades the row
  `--paper-sunk`. The back cover is the last row, after the chapters, in italics with no number.
- **A chapter.** Left page the compact contents (17px titles, no summaries, the current one reversed in ink). Right
  page: the number (display 800, 96px), then the chapter title field, then the text field, which fills the rest of
  the page and scrolls inside itself (`field-sizing:fixed; overflow-y:auto; white-space:pre-wrap`). "Remove this
  chapter" (quiet) at the foot, asking in place as today. No "What you said", no quotes, no Rewrite chapter.
- **The back cover** opens like a chapter: one text field, no number, no title, and it cannot be removed. It is no
  longer on the title page.
- **The design pen.** One 44px square pen button (2px ink line, white; ink with white icon on hover) at the left
  page's foot, 18px from its left and bottom edges, over the art. `aria-label` "Change the design".

**The Librarian block, under the book.** One black block (`--ink`, white text), 56px below the book,
`padding:34px 40px 36px`, two columns `minmax(0,1fr) auto`, gap 48px: a white `.caption` "The Librarian", the next
question it will ask in Newsreader italic 500 32px/1.2 (at most 640px), and on the right "Continue with the
Librarian" (the page's one red button). With a round already open the button reads "Continue adding to your book".
With no round open there is no question yet, so the line reads "There's more to your story." in the same type
(Josef, 2026-11-24).

**Changing the design.**

1. The pen closes the book: the cover swings shut about the spine as on the shelf, and the closed book slides left
   and shrinks to 0.8 (about 378 x 550), into a 440px column. The picker opens beside it (64px gap).
2. The picker: "Choose a design" (Newsreader 600 34px), then the two kinds as tabs, "Mosaic" and "Watercolour"
   (display caps 15px, 44px tall, the current with a 3px bar). It opens on the kind the book wears now, with its ten
   designs and the current one marked. There is no screen before it to choose the kind.
3. The designs: a 5-column grid (gap 16px 18px), each your own book's cover with your title and name at 0.56 of
   the shelf size. **No names or descriptions under them**: the art speaks for itself. The unchosen ones sit back:
   `opacity:.5; filter:saturate(.45); transform:scale(.92)`. The chosen one: full opacity and colour,
   `scale(1.06)`, no box around it. The change between them is 0.2s.
4. **Choosing paints in.** The closed book's current art fades back to plain paper (0.4s), then the new cover's
   quick clip plays in place on the closed book (about 4s; a watercolour paints itself in, a Mosaic cover builds
   from the bottom up). The book does not rotate. A newer choice during a clip starts over from paper. Reduced
   motion: the cover simply swaps.
5. "Use this design" (red) keeps it and opens the book again with the new scene on the title page; "Back to my
   book" (quiet) opens it again unchanged. The choice is stored on the book (`design`, PATCH /books/me), and every
   screen draws it; a book with none keeps the art its id gives it.

**Names.** The pixel-band style is "Mosaic" wherever its name shows (it was Strata). Code names can stay.

**Removed from My book.** The question from a reading (take it out of the code), the next-questions list (sparks),
Undo changes, What you said, the Take off the shelf link (now the switch), and Rewrite chapter and Rewrite back
cover.

**Everywhere, the shelf's reader included.** A chapter title in any contents list never underlines on hover
(`BookReader.css` `.br-toc button:hover .br-toc-title` loses its underline; the row shade stays), and the reader's
contents drop their dotted rules (`border-top/bottom: 2.5px dotted`) to match.

**Phone (board's phone frame).** One page at a time, as the reader does on a phone: the title page with its fields
and the design pen (14px in from the foot corner; the page keeps 210px under its fields for the art), the contents,
then the Librarian block at full width with its button full width. Gutter 16px, "My book" 34px, the switch beside
it. The contents drop their own heading (the tabs above say Contents) and the rows sit on the page's text edge:
padding 66px 18px 12px, columns `24px 1fr 12px`, gap 10px, row padding 13px 0, titles 18px, summaries 13.5px.
The picker on a phone is not drawn: proposed, a sheet from below (3 columns of designs) over the closed book.

**Not decided here (product, ask Josef):** what My book shows for a member with no book yet, and whether the
avatar should open My book with the My book tab dropped from the nav and Settings moved under the book (Josef
raised it on 2026-11-23; not drawn or approved yet).

### Build handoff: joining, confirming and signing in (StartJoin, approved by Josef 2026-11-24; built 2026-11-24, `web/src/features/auth/`)

The task: join, confirm your email or sign in, on a desktop screen, with the book you are about to write in view.
Source of truth: `docs/design/shelf/project/StartJoin.dc.html` (canvas page "Getting started"). It replaces the
card on dots in "Signed-out pages" below at 960px and up; phones keep that entry except where noted.

**Top bar.** 72px, paper, a 2px ink rule under it, 44px side padding: the wordmark, and at the right one link to
the other page ("Sign in" / "Create an account"), display caps 700 15px, `letter-spacing:.14em`, ink, underlined
2px at 5px offset. It isn't repeated under the form.

**Two halves.** A grid `minmax(0,1fr) 560px` filling the window under the bar (728px on the board).

- **Left: the book.** The dot ground (`radial-gradient(circle, var(--ink) 1.3px, transparent 1.7px) 0 0/6px 6px` on
  `--paper`) with a 3px ink rule on its right. At the top, 56px in, the Librarian's line in a caption box (white,
  3px ink line, `padding:18px 24px 20px`, at most 520px, a hard offset shadow `8px 8px 0 -1px var(--paper), 8px
  8px 0 1px var(--ink)`), in Newsreader italic 500 32px/1.2: "You are the author of the book you haven't written
  yet." (join and confirm). Sign in and the reset have no caption box (Josef, 2026-12-02), except sign in's "Your
  session ended" line when that happened. At the foot, the book standing on a shelf, centred: 351px wide at
  236:344 (30% over the board's 270, Josef 2026-12-02), or less where the half's free height asks, so it always
  stands on the shelf with 32px or more above it (at 1280x720 join's is about 268px, sign in's 325px); on a short
  window the 56px over the caption, the 72px under the shelf and the form's 64px top give way first. White, 3px ink line, radius 3px 6px 6px 3px, the hinge a 3px
  line 6.5% in, a 4px dot shadow 7px down-right, three blank title lines (`--paper-sunk` with a 2px `--rule`
  under, 84%, 100% and 62% wide). The shelf is a 14px ink bar with a 14px diagonal hatch under it
  (`repeating-linear-gradient(135deg, var(--ink) 0 2px, transparent 2px 7px)`), full width, 72px above the foot.
- **Right: the form.** White, `padding:64px 72px 40px`. A `.caption` ("Join", "One more step", "Sign in"), the
  title 16px under it in Newsreader 600 52px ("Join Trove.", "Confirm your email.", "Welcome back."), then the
  form 34px under, fields 20px apart. Fields: label Plex 500 15px, the box 52px tall, 2px ink, white, Plex 17px;
  focus a 3px ink outline at 2px. Hints Plex 13.5px `--ink-2`, unchanged in wording. The red button (at least
  220px) is the only boxed control.

**Join.** First and last name side by side (two columns, 16px gap), then Email with its hint, then Password with
"Show" inside the box at the right (display caps 700 13px, underlined; it toggles to "Hide" and the field to plain
text; `aria-pressed`), "At least 12 characters.", then "Create account".

**Your name on the cover.** The book's author line (display 700, 4.6% of the book's width, caps, `.16em`) shows
"Your name" until a name field has text (since the cover paints itself, in the name's own colour rather than
`--ink-2`, which is too faint over the paint), then fills letter by letter from the two fields as they are
typed: the full name, nothing else. No title on the cover; its art is the painting loop (Motion, below).

**From an invite link.** An invite is the plain sign-up link (Josef, 2026-12-07), so there is no "Invited by" card
and no invite message. An old link that still carries `?invite=` opens the ordinary join page.

**Confirm your email.** The same halves; the book keeps the name. Under the title: "We sent a 6-digit code to
<email>. It works for 15 minutes." (Plex 16px `--ink-2`, the email in ink 600). The code is six boxes, 58 x 70,
2px ink, white, Newsreader 600 34px, 10px apart with an extra 12px after the third. One real input underneath
(`inputmode="numeric"`, `autocomplete="one-time-code"`, maxlength 6); typing moves the focus to
the next box, drawn as one heavier 3px border with no ring outside it (Josef, 2026-12-06), Backspace goes back, a pasted code fills all six. Then "Confirm" (red) and "Send me a new code"
(quiet), and at the foot "Wrong address? Start over" (Plex 14px `--ink-2`, the link in ink).

**Sign in.** The same halves, the book with its title and no name. Email, Password with Show, then "Sign in" and
the quiet "Forgot your password?" beside it.

**Resetting a password** (approved by Josef 2026-11-24; `ResetPasswordPage.tsx`, at `/reset-password`, which the
reset email links to with `?email=`). The same halves and line as sign in, caption "Sign in", title "Reset your
password.": the email and "Send me a code"; then "If <email> has a Trove account, we sent it a 6-digit code. It works
for 15 minutes." (the same whether or not it has one; from the email's link, "Enter the 6-digit code we emailed to
<email>."), the six code boxes, "New password" with Show and "At least 12 characters.", "Reset password" (red) and
"Send me a new code" (quiet), and "Wrong address? Start over" at the foot. A reset signs every session out, so the
page signs in with the new password and goes to the shelf (an unconfirmed student goes to confirm their email).

**The title on the cover.** Every book here carries the working title "What Only You Know", lettered as the shelf's
covers are (Barlow 800 caps at 16.5% of the book's width, line-height .92, balanced), top left, with the name 5% under
it on join and confirm. Over the dark paint of mesa, city and lighthouse at dusk (in their loops from about 1 s to
21 s, and on their stills) the title takes the cover's own light ink and the name sits on a white knockout, as on a
Mosaic cover; everywhere else both are in ink. Measured on every loop's frames, the darkest 5% behind each: 4.9:1 or
more on the seven other covers all the way through, and on the three dark ones at rest. On those three, for about a
second and a half as the dark sky lands and as it lifts, the title's ground is half dark and half paper and neither
colour holds (it dips to about 2:1); the switch falls at the crossover to keep that short. The name, on its knockout,
holds throughout.

**Motion: the blank book paints itself** (board StartPaint, approved by Josef 2026-11-23; built 2026-12-02,
`PaintingCover.tsx`). On join, confirm, sign in and the password reset, the white cover plays a watercolour's slow
`loop` clip (25 s: it paints in, rests, washes back to paper) full-bleed under the hinge line and the name, which stays
in ink at the top left. When one ends the next begins: all ten watercolours in a shuffled order with no repeats, and
a new round never opens on the cover that just played. The blank title lines go. Only watercolour plays here. One
clip loads at a time; the next is fetched 4 s into the current one. Reduced motion: no video, one finished cover. The
phone book is 150px wide, as on the board's phone frame.

**Phone.** The book on a short dot band at the top (the caption box 16px in, 12px 16px 14px padding, 21px type;
the book smaller, on the shelf bar 28px above the band's foot, the band's foot a 3px ink rule), then the form full
width under it (`padding:26px 18px 40px`, title 38px, names stacked, fields 16px apart, the button full width). The
code boxes are 46 x 58 at 28px, 7px apart, 6px extra after the third. Top bar: the shared `--bar-height` and `--bar-inline` (the wordmark in its one place, 2026-12-08).

### My book's Librarian: the question, and a page to answer on (LibrarianMarkPlaces I; approved by Josef 2026-12-07; built 2026-12-07)

`web/src/features/book/MyBookPage.{tsx,css}`, `LibrarianSpectacles.tsx`. Replaces the black Librarian block.

- **The block:** paper (white), edge `--line-heavy`, radius `--r`; the screentone in from the right, gone by the
  middle (narrower on a phone); the big drawn spectacles (paper face, heavy ink line, depth down-right) on the left.
- **Asking** (on the shelf, or with a round open): "The Librarian asks" and its next question beside the mark, in
  the italic serif. Under the question, in line with it, a white pad: `--line-heavy` edge, `--r` corners, no shadow
  of any kind; the caret already blinking before "Start typing your answer"; red "Answer →" inside, bottom right
  (across the pad on a phone). Answer goes on to the interview at once, which shows its usual wait ("The Librarian is
  thinking…") while the words and the following question are written; never a grey button. An answer that doesn't go
  comes back to the pad with its words and the reason in a plain white error box (no dot tone on the block's tone).
  The pad's words are kept by the page, so a trip to the Design studio keeps them.
  While the question is drawn (a few seconds, first visit after a round), its two lines' places show in dot tone.
- **Other states** (draft, writing, changes waiting, removing, write failed, nothing to ask) keep their line and
  buttons, to the right of the words, in the same block.

### The interview, direction A (InterviewA, InterviewWelcome, InterviewEnd, LibrarianExpressions; approved by Josef 2026-12-07; built 2026-12-07)

`web/src/features/interview/` (`InterviewFrame` `AskFrame`, `Welcome`, `EndOfInterview`), `web/src/ui/Floor.tsx`,
`web/src/ui/rig/`. Replaces the notebook layout ("The question page" and "The Librarian's notebook" below).

- **One screen:** the spectacles (46px; 30px on a phone) and a "Question n" eyebrow at the head of the serif question,
  the answer box standing on the floor, the red pencil only inside the box. No notebook, no quote of the member's
  words. The foot holds Speak, Skip and red Send answer; "Saved" appears quietly. No progress line and no way to
  finish early: the interview ends when the Librarian has enough (Josef, 2026-12-07). Adding to a book has "That's
  enough. Write the changes" (AddingEnough; built 2026-12-07): the Speak button's kind, never red, at the right of the
  head row on a wide screen and full width 12px under the box on a phone, from the API's `can_finish`.
- **The floor (`Floor`):** ink dots (1.1px, 5px apart) rising from the foot of the window, solid for the first 18%,
  fading out by the top of its height (62%; 44% on the welcome). On a phone it stays at 40%, and the reveal's
  cover-coloured dots at 70%, so it never sits behind words or options (Josef, 2026-12-07). Fixed, behind everything. A `halo` colour turns it
  to the cover's colour (used by the reveal and the Design studio).
- **The spectacles are the Librarian (`LibrarianRig`):** one inline SVG of three paths rebuilt each frame from
  springs (a port of `docs/design/librarian-motion/rig.py`). Solid ink, never red; at rest exactly the approved
  glyph. Quiet by default: hello then listening on arrival; a wink on Start; curious while a question types in and
  until the first key; listening afloat (a 4s bob, a blink every 6 to 10s); resting after 15s with nothing typed,
  waking on a key or a click; noted then reading on Send; looking away on Skip; a wink then reading on "That's
  enough" (adding to a book). Below 32px only listen, read, noted and wake play. A hidden tab stops it. Reduced motion: still.
- **Questions type in** at about 40 characters a second; the box waits empty until the question is whole. Sent, the
  question and the words go a shade lighter (`--ink-2`) and the foot shows three dots in place of its buttons.
- **The answer box:** 18px top padding (12px on a phone), line height 1.6; only a marked word's line opens for a red
  pencil note. On a phone with the keyboard up, the floor goes and the screen packs above the keys.
- **The welcome:** the spectacles (150px; 86px on a phone), "The Librarian" (13px; 11px on a phone) 2px under their
  box, which keeps the rig's clear space under the frames, as on the board (Josef, 2026-12-07), then 30px (18px) to the
  one headline, "What you tell me becomes the chapters of your book.", then the setup card on the floor (your place
  at CWRU, a résumé, red Start in its foot). The entrance plays on the first visit only: the rig's `enter`, the words
  fading up from 0.6s over 400ms, the card 120ms later; Start is live at once. A return gets a hello.
- **Welcome back** (coming back to an unfinished interview after an hour or more): the welcome's language with no
  card. The spectacles say hello in place (no entrance), "The Librarian" under them, one headline, "Welcome back.",
  then where they left off in the sans (19px; 16px on a phone), "Last time you were telling me about …", left out when
  there is no topic yet, then the one way back in, red "Back to the question". No "saved" note.
- **At the limit** (`at_limit`: 18 questions with too little for a book; UI Design, 2026-12-07): the ask screen with
  no question waiting. The eyebrow reads "The interview"; the Librarian's line takes the question's place and types in
  as a question does, the spectacles curious once and then listening: "I need a few more moments, in your own words,
  before I can write your book." No box: 42px under the line (24px on a phone) one red "Keep answering" (full width on
  a phone), three white dots in its label's place while the next question comes. The way out is the header's "Leave
  for now". Coming back to it, the line is simply there.
- **The end:** when the Librarian has enough, the question and the box sink 12px and fade (400ms); the floor stays. The
  spectacles glide to the centre and grow to 230px (0.6s ease-out) and write, with "That's enough for a book." (serif,
  50px) under them. The wait is only for the titles, held at least 1.2s. Then the line fades (200ms), the spectacles
  watch, and the book rises in front of them; they fade unseen while it paints in and the floor eases to the cover's
  colour (about 4s). Reduced motion: still spectacles with the line, then the reveal fades in finished.

### The reveal and the Design studio: one watercolour book (StartRevealOne, StartStudio; approved by Josef 2026-12-07; built 2026-12-07)

`web/src/features/interview/BookReveal.{tsx,css}`, `web/src/features/book/studio/` (`Book3D`, `DesignStudio`).
Replaces the shelf of white titles below for the end of the interview, and `DesignPicker` on My book.

- **The 3D book (`Book3D`):** the app's lettered book as the front face of a 340 x 496 book, 44 deep, at `--k`
  (1 on desktop, .88 tablet, .62 phone), turned `rotateY(26deg) rotateX(3deg)` at 1700px perspective. Back in ink,
  page block and top in the paper's ruled tone, and the cover painting wraps round the spine. No drop shadow.
- **The floor, not a halo (InterviewEnd, 2026-12-07):** the ground is the interview's floor (`ui/Floor.tsx`), dots
  rising from the foot of the screen and fading upward, in the cover's own colour (`halo` per design in the
  watercolour `manifest.json`), 9px apart and a little larger than the ink floor's. It runs under the whole page. A
  typed `--halo` property eases to a new design's colour in 1.2s. The ring halo is gone.
- **Motion, one element the whole way:** it rises from below the screen, turning to three-quarters, fully opaque
  (1.2s ease-out, no bounce; at the interview's end it passes in front of the Librarian's spectacles), the clip
  paints the cover in from white, the title fades in, then it floats (10px over 3.6s). It moves between places
  (centre, beside the page, the studio's stage) by transform only, about 0.6s ease-out, while what is beside it
  fades in. A new title crossfades on the same cover (0.4s); a new design goes back to paper, then its clip paints
  it in. Before opening it eases its float and turn to rest (0.45s), and the reader's one opening takes over in the
  same place and size. Reduced motion: fades only.
- **The reveal (RevealPick, 2026-12-07):** the Librarian's spectacles (46px, listening) and "The Librarian" over
  "Here is your book." beside the book; the three titles as compact options, the lead title (`titles[0]`) chosen,
  and a fourth row for a title of the member's own: "My own title" in italic serif on a grey line
  (`color-mix(in srgb, var(--ink) 32%, var(--white))`, not dashed). Choosing it puts the cursor in; the cover
  follows as they type; left empty, the title chosen before stands. Red "Open my book" and beside it "Edit design ✎",
  a white secondary button (the Cover slab and its fan are gone). If the inside isn't written yet the book holds on
  its cover: the titles grey out, the button stays pressed and a white line fills along its foot (by
  time, as the API reports no progress), then it opens into the review. No "Leave for now".
- **The review (frame 5, "The book opens"; replaces StartReveal's review, below):** no line above the book, only
  the wordmark. The book opens onto its title page with the chosen design's scene, and the full contents, back
  cover last. The title and every chapter are fields that save as you type. Red "Put it on the shelf" under the
  book on the right, its right edge flush with the book's right edge (on a phone, the page's); no shadow (Josef,
  2026-12-07). No
  "Leave for now" and no "See the other titles". A visually hidden "Your book" is the page's heading.
- **The Design studio:** the book large on the floor, recoloured by each design tried, beside it "Design studio", Shuffle, every watercolour as the
  member's own cover in a grid that scrolls inside its panel (5 across, 4 on a tablet, one sideways row on a
  phone), the tried one at full colour and stepped forward, the rest sitting back. Red "Use this design" and a
  quiet "Back to your book" (from the reveal) or "Back to my book" (from My book's pen, where Use saves to the
  shelf at once).

### The reveal: titles on a shelf, the book open while it's written, review in the book (StartReveal, 2026-11-24, Trove UI; approved by Josef; the review, frame 6, replaced by StartRevealOne frame 5 on 2026-12-07)

`RevealParts.tsx`, with the book frame from `IntroBook.css`.

- **Titles:** three white books rise onto a shelf, 120ms apart. Each title types onto its cover (24ms a letter), its
  reason fades up under the shelf, and the next book starts 0.7s later. The whole book is the choice (a pressed
  button). The pick lifts 26px in 0.25s, its outline thickens and its bookmark slides in, with "Your pick" over
  its reason. The other two sit back at 92%, half opacity, desaturated, as in the design picker. On a phone each
  book is a row with its reason beside it.
- **The book opens (Josef, 2026-11-24):** after Choose, the other two books slide away (0.32s), then the chosen
  book comes forward and opens as the reader's does: from about the shelf book's size, its right half where the
  book stood, its cover swings open about the spine (850ms on the reader's open ease) while the board's left
  half appears under it. It lands on review, or, if the book isn't written yet, on the open book with the
  writing line until it is; never a blank page. It opens once per pick, never after a reload. Narrower screens
  and reduced motion crossfade.
- **Writing:** the chosen book stays open on screen for the whole wait: its title page, and a contents page of
  blank places.
- **Review (replaced by StartRevealOne frame 5, above):** the same open book. The title is a field from the start,
  with the name under it (the Librarian's sign-off was removed, Josef 2026-12-07). The contents have no dividers, and each entry's text is clamped to two lines. The back cover is the
  last entry, in italics with no number, and has its own tab. A chapter opens to its title and text as fields;
  the back cover opens to one field. Every field saves a moment after typing stops, and on leaving it. Remove
  chapter is on the chapter's own page and asks in place. "Put it on the shelf" (red) and "See the other
  titles" sit under the book. The contents fill row by row as review opens.
- Reduced motion: everything is there at once.

### The interview's first screen: the book introduces it (StartInterview, 2026-11-23, Trove UI; approved by Josef); replaced by direction A's welcome on 2026-12-07

The task: say what the interview is before it starts, without a band or a form. `IntroBook.tsx`.

- The shelf's open book, empty, under the plain top bar (`IvTop`).
- **The title page:** three lines type in, in Newsreader 600 30px, one letter per 24ms with a breath between lines.
  Skip sits where Close sits on the shelf's book. When the lines are done they settle to 22px.
- **The contents page:** three chapter places draw in, a number and two blank lines each, as the second line types.
- **Under the lines:** the member's place at CWRU (Current student, Alumni, I am a founder; no helper lines) and
  one optional résumé line ("A résumé, if you like", Drop a PDF here, Choose a PDF; then the file's name and
  Remove). The résumé goes with Start. Start stays greyed until an affiliation is ticked, with "About 10
  minutes" beside it, and the wait's line takes that place after Start.
- Skip, and reduced motion, open on the end. On a narrower screen the two pages stack.

### The interview opens on question one (StartOpen, 2026-11-23, Trove UI; approved by Josef); replaced by direction A on 2026-12-07

The task: a new interview should feel like the Librarian greeting you, not a form. After Start, the question
screen itself is the welcome.

- **Layout, every question:** the question runs the content's width across the top, at most 980px. The answer
  card and the notebook sit under it, side by side, their tops level.
- **The welcome (option A, Josef 2026-11-23):** page one of the notebook writes only "hello, <first name>." in the
  Librarian's hand (`Notebook` `welcome`), at 0.35 of the notebook's pen pace (Hand `pace`).
- **The question:** it types in at the top at once, beside the hello, one letter per 28ms (`TypedQuestion`). Its
  place is held at its final size from the first letter, so nothing under it moves. Then the keyboard goes to the
  answer, unless the member has already gone somewhere.
- **The notebook is a fixed sheet:** its height comes from the screen, never its content: from where it starts down
  to 44px above the window's foot. The phone's sheet is unchanged.
- **Reduced motion:** everything is there at once. An interview already under way opens without the welcome.
### A book landing on the shelf (2026-11-24, built from board StartReveal step 7, which Josef approved; `web/src/features/interview/ShelfLanding.{tsx,css}`)

The task: the payoff at the end of the interview. The member's book, still white, goes onto the shelf among other
members' books and its cover arrives. Only the shelf is the component; the interview page keeps the Librarian's
line, the words and the buttons.

- **The still frame.** Books stand on one `.ledge`. The member's book is the large book (236 x 344) in the middle,
  pulled slightly forward: it stands 18px proud of its neighbours (17px on a phone). The neighbours are shelf books
  (176 x 257; 141 x 206 on a phone) under a light dot tone of paper dots, never a blur or fade. 48px of room is kept
  above the books, so a lifted book is never cut off. Neighbours past the edges are cut off
  sideways; the page never scrolls sideways.
- **Landing (1.6s).** The closed white book starts where the open book closed, turns to face the member about
  its spine (from 18°, in its first 0.64s) and travels down on one move. Its neighbours slide apart to open its gap (0.9s). It settles on one soft ease-out
  (`cubic-bezier(0.25, 0, 0.1, 1)`), with no bounce and no overshoot. Its dot shadow comes as it touches the shelf.
  Transforms only, as in the open book.
- **The cover arrives (about 4s).** The art's quick clip (`anim` in `ui/art/bookArt.ts`; Josef chose the quick
  timing over the board's 13.5s) plays muted, inline and without controls, exactly where the cover art sits,
  under the title and name. Those are in ink on the white cover and take the cover's own ink as the paint
  reaches them. The clip's last frame is the cover, so on `ended` the still cover takes its place with no jump.
  If the clip can't start within 2.5s, the still cover fades in (480ms) instead.
- **Reduced motion.** A 200ms crossfade to the finished frame, with the still cover.
- **On a phone** the shelf books keep their desktop look and art for this screen (the board's phone frame), at
  the sizes above.

### Wide pages (2026-11-23, Trove UI, at Josef's ask; `web/src/ui/AppShell.css`)

The task: the plain pages (Settings, Checkouts, the meeting, messages, checking out) sat in a narrow
column against the left edge on a wide screen. They now use the width, still left-aligned, in one of two layouts.
Phones and tablets keep the stacked page.

- **Rows (`.page-row`, from 960px): for settings-like pages.** Each section is a row under a 3px ink rule.
  - Left (`.page-row-head`): the section's heading (Newsreader 26) and what it means, in `--ink-2`, at most 34ch.
  - Right (`.page-row-body`): its controls on a `--paper-sunk` panel (5px radius, `--s-6` padding). White
    fields read clearly on it.
  - A row whose whole content is one checkbox or button adds `.page-row-bare`: no panel, since the rule already
    frames it.
  - A lone field keeps a 36rem measure. Related short fields may pair up (`.settings-pair`).
  - Columns: `minmax(220px, 1fr) minmax(0, 2.2fr)`, gap `--s-8`. The page is `.page-wide`, at most 1320px.
- **Rail (`.page-rail`, from 1100px): for pages about one checkout.** The page's head (way back, caption,
  title) holds the left column under a 3px rule. The title steps down to 32px there, so a long name stays a head
  and doesn't become the page's focal point. It stays in place as the page scrolls. The work reads
  beside it in a column of at most 800px, starting on the same rule line.
  - Columns: `minmax(280px, 1fr) minmax(0, 800px)`, gap `--s-8`, at most 1320px.
  - A form in the work column sits on a `--paper-sunk` panel (the note on Check out, the reply on Messages).
  - Where the page knows its book, the book itself (`BookObject`, shelf size) goes under the head (Check out).
    Otherwise the rail is just the head: no decorative tone in it.
- Checkouts keeps its own two-column card grid, out to the same 1320px. Past meets stays stacked: a rail holding
  only its title doesn't earn the width.
- Links in these pages are ink and underlined, never the browser's blue.

```html
<main class="shell-page page-wide"><h1 class="page-title">Settings</h1>
  <section class="page-row"><div class="page-row-head"><h2>Email</h2><p>…</p></div>
    <div class="page-row-body page-row-bare">…</div></section></main>
<main class="shell-page page-rail"><header class="page-rail-head">…<h1 class="page-title">…</h1></header>
  <div>…the work…</div></main>
```

### Searching the library (D2, 2026-11-22, Alvisa)

- The square search field in the header is the entrance, not an editable field. Clicking it, focusing it, or
  pressing `/` opens a full-window native modal over the current page. The modal is paper at 94% opacity, so the
  page remains faintly visible but is inert. Escape and the top-right close button return focus to the header field.
- The modal repeats the field at reading width with one Search button. Two characters start a search after 200ms;
  typing further replaces the results live, while Search or Enter runs immediately. Search covers only published
  book text and authors' full names, and does not expose interview quotes or other private source material.
- Results are books, not generic text rows: each one uses the same physical cover as the shelf and has a short
  matching excerpt beneath it. Selecting the cover moves directly into the existing full-screen book reader.
- The result shelf is five columns on a wide screen, three on a tablet and two on a phone. Loading, empty and error
  states stay in the same results area, without counts, filters or suggestions generated by AI.

### A page that broke (2026-11-22, Ellie; `web/src/ui/ErrorBoundary.tsx`)

Task: a bug in one page never blanks the app. The page's place shows the empty-state frame (`.empty`, dotted)
with a Newsreader heading "Something went wrong on this page", one plain line ("It's not something you did. Try it
again, or go back to the shelf."), a secondary "Try again" and a quiet "Go to the shelf". The top bar stays, and
moving to another page clears it. The tab icon is the wordmark's tilted ink square on paper (`web/public/favicon.svg`).

### Opening a reader's book (D1, 2026-11-18, Alvisa)

- A modal book spread covers the whole app, with an ink backdrop at 94% opacity (superseded: the scrim, 2026-12-05). This stronger
  dimming and the slower opening are Alvisa's explicit choices for focusing on the selected book.
- The closed cover starts at the selected book's position. Growth and its leftward hinge rotation
  overlap, settling into a two-page spread. This action-triggered opening is an exception to the
  usual 120ms motion; reduced-motion preferences remove the travel and page turns entirely.
- The left page carries the title and full name. The right page starts with Contents; chapter
  titles are measured at the actual page width and paginated to fit, never truncated to fit more.
  Selecting an entry turns to its summary. Back to contents and previous/next page controls are
  quiet; Ask to check out is the one red action. Escape or Back to shelf closes the reader.
- The spread stays two pages on small screens, with smaller gutters, wrapping text and scrollable
  page content when necessary. Native modal focus containment keeps the background inert.
- Implementation: `web/src/features/discovery/BookReader.tsx` and `BookReader.css`. The static
  Librarian example remains; its preview identifies itself as an example and cannot be checked out.

### The open book in motion (D1, 2026-11-21, Trove UI with Josef)

Task: open, read and close a book as one physical object. Built in `web/src/features/discovery/BookReader.{tsx,css}`,
workshopped with Josef frame by frame. Rules it keeps, for any later change:

- **One object, printed.** The book is a 3D object (`preserve-3d`): cover slab with rims on all four sides, page block
  with fore-edge, head, foot and spine faces, a board and a spine strip. Closed, it is the shelf book exactly: its
  type, hinge, padding and line breaks are measured from the very copy clicked and frozen (`printCover`,
  `.br-line`), its art stretched to the cover. Everything on a page is printed on it: the spine's dot shade
  (`.br-left::after` / `.br-right::after`) and the turned-down corners travel with the paper. Nothing fades,
  scales or reflows on its own, and nothing appears mid-flight: a book's contents and art load when it is pointed
  at, and it waits closed in its place (at most 0.6s) until they are in.
- **Opening (850ms).** It lifts from its shelf place, turns about its upright axis only (head and foot never tip),
  lands a touch large (1.2%) and settles; the cover lifts at once and slows into the spread; the spine strip
  unfolds from the spine line on the cover's curve. Only transforms and opacity animate, so it runs on the
  compositor.
- **Closing (560ms).** Its own curve, not the opening reversed: prompt from the first frame, no swell, slowing onto
  the shelf, back to the copy it came from (a book on two shelves leaves only the clicked copy's place empty).
- **Around it.** The scrim: one full-window layer, a paper wash at 76% with ink dots at 34% over the shelf (changed
  2026-12-05 from paper 55% and dots 62%, at Josef's ask; the shelf itself is never faded separately, which flashed it); the clicked copy's dot shadow dissolves out as it lifts and back as it returns.
- **Turning.** Each leaf is six hinged strips that curl as it turns (edge leading, then trailing); a jump turns a
  leaf per spread passed (up to four, 110ms apart), each stacking above the last. Both pages carry a corner:
  forward at the right page's foot, back at the left's from the first chapter on.
- **Art inside.** The book's page art lies behind every left page, the title page and each contents page alike,
  anchored to the foot.
- **The Librarian's pick** on desktop is 260 x 379 with 33px / 15px cover type, and the words beside it stop 24px
  before the burst at every width.

### Growing books (T33, 2026-11-08, design session)

Frames: canvas page "Growing books" (boards `GrowingG1`..`G5`), each at desktop and phone width.

- **Toggle pair (Approve / Decline).** Two `.button-secondary.sm` joined with a −2px overlap; the chosen one has
  `aria-pressed="true"` and is filled ink with white text (never red). Declined content is struck through, so the
  state shows without colour. Used for one decision per row with no side effect until a later confirm.
  `.button[aria-pressed="true"]{background:var(--ink);color:var(--white);border-color:var(--ink)}`
- **Change card (`.chg`).** A white panel, 3px ink outline: caption chip (New chapter / Improved chapter), status word
  at the right, the one italic line on what changed directly under the chip, two columns "Now" and "Proposed" (Proposed has a 4px ink left rule; a new
  chapter's Now is a dotted "Not in your book yet.", a removal's Proposed is a dotted "Comes out of your book."), then the toggle pair.
  On a phone only Proposed shows, with a quiet "See what's there now" that opens Now in place. Added words are underlined; a declined card strikes
  only its title. The status word is Approved, Declined or Not decided.
- **Author-only quotes (`.quotes`).** A 4px ink left rule and Newsreader italic under a chapter, behind a quiet "Show what
  you said" button. The chapter list says once that only the author sees them.
- **Quiet inline action (`.spk`).** A private margin note, not a reaction: the plain text link (`.button.tl`) at 14px in `--ink-2`,
  sentence case, underlined, 44px tall, no plus or tick mark, no width of its own, −12px left margin so its text lines up with the
  host's text. After the press it becomes a plain sentence with an Undo link. It makes no assumption about the row it sits in, so a
  page owned by someone else can mount it at the end of a chapter's content. Hover or focus shows a small `.tip` panel (2px
  outline, white) with one sentence. Build it with `aria-label` that includes the chapter title, and read the saved state from the
  member's list so it survives a reload.
- **Small buttons are 44px.** `.button.sm` (Approve, Decline, Rewrite, Remove, Try again, Choose a PDF) keeps `--tap` height; only its
  padding and type size shrink. Toggle buttons carry `aria-label="Approve: <chapter title>"`.
- **The wait (`.empty.waitbox`, `aria-busy`).** A dotted panel with one plain sentence and a quiet way out. No spinner and no
  progress bar, because the length is unknown and a bar would imply a count.
- **Plain text link (`.button.tl`).** For a quiet action that reads as a sentence, such as "That is enough. Write the changes"
  or "Add a PDF so my first questions fit you": Plex Sans 400, 15px, sentence case, underlined, 44px tall. Caps are for
  short display-face labels only, so a sentence is never set in caps.
- **Added words (`ins`).** In a Proposed column, words that were not in the Now text are underlined (2px, offset 3px), so the
  difference shows without colour and without a second column to compare.
- **Remove in place.** The row turns into "Remove this chapter?" with quiet "Remove" and "Keep it", on a dot tone with the text
  on a white chip. No dialog.
- **Interview review.** The book object (`.book`) beside its title, "by" line and back cover, then quiet "Rewrite the back cover"
  and "See the other titles"; chapters in the member's first-person words with "Show what you said" under each; quiet Rewrite
  and Remove per row. The page scrolls; the red button ends it.
- **My book layout.** The book object (`.book-lg`, `.book` on a phone) beside its title and blurb; chapters as a ruled list
  with dotted separators; a narrow aside holding the reading question and the sparks list. One red button: the next step
  for the book's current stage (Start the interview, Review your book, Add to your book, Continue adding, Review the
  proposed changes).

### Editing your own book (spec-editing.md, 2026-11-15, Trove UI)

Superseded where they differ by "Build handoff: My book D2" above (fields by default, autosave, the shelf switch).

- **Edit in place (`.ed-form`).** A quiet "Edit" (`.button-quiet.sm`, 44px) under the text it edits; the text becomes
  `.field`s where it stood, labelled ("Title", "Back cover", "Chapter title", "What it's about"), with a secondary
  "Save" and quiet "Cancel" (never red: the screen's red stays its next step). Typing past the limit is allowed and
  says so under the field, and Save waits; nothing is cut. A refusal from the server shows as a `.message` under the
  fields, in its own words, and the fields keep what was typed. The edit is kept as a draft while it's open, so a
  refresh reopens it. Cmd/Ctrl+Enter saves, Escape cancels.
- **Take off the shelf.** A quiet link under the chapters, asking in place (as **Remove in place** and Undo do):
  "Take your book off the shelf? …" with quiet "Take it off" and "Keep it on the shelf", focus on keeping it. An
  off-shelf book's caption is "Off the shelf", a plain note says what that means, and "Put back on the shelf" is
  the page's red action.

- **Checkouts page** (2026-11-15, Ellie; regrouped 2026-11-22, `web/src/features/checkouts/Checkouts.css`, `.co-*`).
  Task: see what needs you, then follow the rest, without a feed. Three groups under display-caps headings with a
  rule: **Waiting on you** (a request for your book, a "Did you meet?" to answer; "Nothing needs you right now." when
  empty), **Under way**, and **Earlier** (closed checkouts as one dotted-ruled line each: title, "<name> · <status>",
  and a Past meets link when there is one). Your book and books you've checked out mix within a group. Live
  checkouts are Folio `.surf` cards, two to a row from 820px: the name or title in Newsreader, one meta line, and a
  status label at the top right (above the name on a phone): outlined while it waits on someone ("Asks for your
  book", "Waiting"), solid ink once "Accepted". The other member's note (`.checkout-note`) shows only while it's
  waiting. **No red on this page**: no single action is the next step for everyone. Declining asks once, in place
  ("Decline …? Decline / Keep it"), not in a dialog. The unread sign is a dot and "New message", never a number.
- **Check out form** (2026-11-15, Ellie, `CheckOutPage.tsx`). The book's title, byline and blurb, then one
  textarea and the screen's one red button, "Ask to check out", with the note "A thirty-minute video call, if
  the author says yes."
- **Conversation** (2026-11-18, Ellie, `web/src/features/messaging/MessagesPage.css`). Task: read and write a short
  thread inside a checkout. Each message is a `.bubble` (speech is the one rounded shape) in the working face,
  not the Librarian's italic, because these are people's own words to read. Everything stays left-aligned;
  your own messages get a fine dot-tone fill instead of moving to the right. App notes (a confirmed time) are a
  plain line between dotted rules, never a bubble. One red button, "Send". No read receipts, typing dots or
  counts; the only unread sign is the private "New message" caption on the Checkouts page.
- **"Did you meet?"** (2026-11-18, Ellie, `web/src/features/checkouts/DidYouMeet.tsx`). Task: answer privately
  whether the reading happened. A `--paper-sunk` box with the question in Newsreader ("Did you meet <name>?"), one
  muted line ("Only you see your answer. Yes or No returns the copy."), then secondary "Yes, we met" and quiet "Not
  yet" and "No". A chosen "Not
  yet" is filled ink, as the toggle pair. Never red, and no confirm step: the line says what a final answer does
  before the press. Once the copy is back, "Not yet" isn't offered.
- **Past meets** (2026-11-18, Ellie; cards 2026-11-22, `PastMeetsPage.tsx`). Task: find the people you've met again.
  One column of Folio `.surf` cards (at most 760px, newest first, so a list of people reads top to bottom and no
  card leaves a hole beside another), each with a bookmark hanging from its top edge near the right corner (an ink
  ribbon with a notched tail, `.past-meet-bookmark`, 16 by 64px): the other person's name and their book, which book
  was checked out and when it was returned, a "Did you meet?" box if they haven't answered, the contact line, and
  "Your conversation". No counts and no red.
- **Loading** (2026-11-22, Ellie, `web/src/ui/Loading.tsx`). Task: a page appears whole, never piece by piece.
  A page renders `<PageLoading />` while it fetches what it needs; the screen stays hidden until none is left and
  the fonts are in, then shows at once. A load under 200ms shows nothing in between. A slower one shows one quiet
  word in the middle of the page, "Loading" in `--ink-2` display caps after the wordmark's ink square: no
  boxes, no spinner and no loop, since nothing animates on load. The top bar waits with the first page, then stays up while later pages load.
  Something slow and optional (the Librarian's pick) keeps its own placeholder in place instead of holding the
  page.
- **Between pages** (Josef, 2026-12-08, `HeldOutlet` in `web/src/ui/Loading.tsx`). Task: changing page never
  flashes. The page on screen stays while the next one renders out of sight; when it is ready, the old one fades out
  over it where it stood, 220ms (search's dissolve), so the two overlap and no frame shows bare paper. It is cut off at
  the header's foot, so the header and wordmark never move. The new page takes its scroll under the fade: its top, or
  where it was on Back and Forward, or the shelf's own place on coming home. Reduced motion, or a slow wait handed to
  the Librarian, is a plain cut. The shelf keeps what it drew (books, the band's book, the block under it) for the
  visit and draws it at once on coming back, reading it again behind and changing only what changed; a cover seen
  once this visit shows from its first frame.
- **Contact line** (2026-11-22, Ellie, `ContactDetails.tsx`). The reveal as one wrapping line: a small display-caps
  "Reach <name>" in `--ink-2`, then the email, LinkedIn profile and phone as links. Used on Checkouts and Past meets.
- **Date-due slip** (2026-11-22, Ellie, `web/src/features/checkouts/Slips.tsx`). Task: see a checkout's one date at
  a glance. A small white card with a 2px ink line, tilted 1.5°: a display-caps label ("Answer by", "Answer due",
  "Meeting") over one printed rule, then the date in display caps ("FRI, NOV 27", or "THU, DEC 3 · 3:00 PM" with
  "Add to calendar" beside it). A plain sentence under it says what happens. Never red.
- **Met stamp** (2026-11-22, Ellie, `Slips.tsx`). Task: mark the moment two people met. An ink rubber stamp, a 4px
  double rule at −8°, "MET" and the day in display caps, on white. On "Yes, we met" it lands on the card with one
  120ms press (motion that answers the click; none with reduced motion) and stays a moment before the card moves to
  Earlier. On Past meets it sits at the card's lower right, below the text on a phone. Ink, never red.
- **The Librarian's empty states** (2026-11-22, Ellie). An empty Checkouts or Past meets page, and an empty "Waiting
  on you", says what will appear in one Newsreader italic line in `--ink-2`, with the Librarian in the third person
  ("the Librarian sets it out here"), then one next step.

### Folio: the shelf front page look (2026-11-19, design session; screens: canvas page "Elevate", board `ElevateK3` "Kit 3 · Folio, for build")

Task: a more finished, deeper paper look for the shelf front page, replacing the flat Manga-screentone cards and the filter chips. **Approved by Josef on 2026-11-19** ("I approve all six", relayed by the orchestrator). It changes the fixed tier in six ways, all approved: cross-hatch shade, the 5px corner radius, the square search field and avatar, the notched bookmark, no dot shadow on the Librarian's black-cover book, and shelf arrows that replace "See the whole shelf" and the tabs and chips.

- **Card (`.surf`).** A white face with a 2px ink line and a dot shadow under it (offset 12px down-right, `radial-gradient(circle, var(--ink) 1.3px, transparent 1.7px) 0 0/5px 5px`). Nothing else under it: no stacked page edges. The spine is a cross-hatch on the left,
  `repeating-linear-gradient(45deg, ink 0 1px, transparent 1px 6px), repeating-linear-gradient(-45deg, ...)`, 60px wide, masked to fade to nothing. Shade is hatching on spines and under shelf ledges; dots are for cast shadows.
- **Corners.** `--r: 5px` on cards, buttons, fields, the avatar and books (book cover 3px 5px 5px 3px); 8px on the black cover. This replaces the square-corner rule.
- **Buttons.** No dot shadow under any button (Josef, 2026-12-07: "too much"); hover and press change the colour only. A secondary button has a white face and goes ink on hover. No stripes anywhere.
- **Header.** A square search field (icon, "/" key hint) and a square ink avatar tile with white initials (no dot shadow, Josef 2026-12-07), both on the same 2px line and 44px height as the buttons.
- **The Librarian's cover.** Black; the burst from Kit 2 converges on a point to the right of the book (`repeating-conic-gradient(... at 80% 50%)`, masked with a dark faded centre); the book has no dot shadow.
- **Bookmarked line.** A card with a spine and an ink ribbon bookmark (22 x 64px, notched bottom: `clip-path: polygon(0 0,100% 0,100% 100%,50% 78%,0 100%)`) for the one thing waiting for you, with an eyebrow, a name and one secondary button. A "Your book" block sits beside it. No number.
- **Shelf.** The shelf name, a 2.5px rule and two square arrow buttons (40px, `aria-label` "Earlier books on <shelf>" and "More books on <shelf>"; the start arrow is disabled at the start of the row), then books standing on one ink ledge (14px) with a light diagonal hatch below.
  The next book peeks in at the right edge. Arrows scroll the row in place; there is no "See the whole shelf" and no extra page.
- **Not part of it.** Index tabs and filter chips were dropped from the front page. The interview is the Librarian's notebook (below), not this kit.

### The Librarian's notebook (2026-11-19, design session; screens: canvas page "Librarian notebook", `LibDesktop`, `LibPhone`, `LibParts`, `LibMore`, `LibReopened`) (the notebook replaced by direction A on 2026-12-07; the marks in the answer box stay)

Task: while a member types an answer in the interview, the Librarian marks it and keeps a notebook. Approved scope is in `docs/librarian-plan.md`.

- **Ink exception.** The Librarian writes in `--red` (white ground 5.0:1). This is an approved exception to "red is the primary action and nothing else": handwriting
  and marks in the interview only (the answer and the notebook), never on a book; thin line-work only, never a filled shape, button, tag or state. The one fill is the paste highlight (red at 20%, multiplied). `--lib: var(--red)`.
- **The hand.** Caveat 600, 23px, tilted -2 degrees, lowercase, ending in a full stop; at most 32 characters on the answer and 60 in the notebook. A fourth face,
  used only for the Librarian's writing (needs Josef's yes). Marks are masks of hand-drawn SVG strokes, so they take the ink colour: `mask: url(wobbly-underline.svg) 0 0/100% 100%`.
- **Marks on the answer (`.mk`).** Anchored to exact words: underline, double underline, strike with a replacement above, loose circle, note only, and the highlight.
  A mark is written (stroke clips in left to right), rests, and is rubbed out (the clip closes from the left), never faded. Only the marked word's line opens (about 30px, 0.35s); the cursor's line, the question and the buttons never move.
- **The notebook (`.nbook`).** A card like the others, with the cross-hatch spine. Text starts just after the spine, with no bullets. Entries: chapter, connection, saving, clip, note.
  Each sits a little off-level (rotation, left offset and size vary per entry) and may carry its own underline or a word rewritten above. A revised entry is struck with a line and rewritten;
  an erased one is rubbed out. A question built on an entry circles it, or ticks a saving.
- **Phone.** The notebook is a sheet that lifts from a one-line peek above the composer; the dot scrim sits behind it.

### Signed-out pages (2026-11-22, Ellie; `web/src/features/auth/AuthLayout.tsx`, `Auth.css`)

From 960px up this is replaced by "Build handoff: joining, confirming and signing in" above once that is built.

Task: sign in, join or confirm your email. The form side of "Reference screen · Sign in" (`SysSignIn.dc.html`), set as
one card in the middle of a comic dot ground:

- **Top:** a plain paper strip with a 3px ink rule under it, holding the wordmark and one quiet link to the other page
  ("Create an account" / "Sign in"). The strip keeps the tone from running behind them.
- **Card:** Folio's `.surf` (white face, ink line, dot shadow), centred, at most 30rem wide. Inside, left-aligned as
  always: a caption, a Newsreader page title, one line in the Librarian's voice (`--ink-2`), then the form with one red
  button. Errors use `.message-error`.
- **Ground:** 7px screentone dots, full strength at the page edges and fading to clean paper around the card, so no
  text sits on tone.

Centred, not left-aligned (a default): a sign-in page has one task and nothing to read beside it, so the card is the
focal point. The reference's dark panel with a book was left out: it needed a sample book.
