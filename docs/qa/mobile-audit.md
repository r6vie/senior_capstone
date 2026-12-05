# Mobile audit: Trove on a phone (2026-12-05, main at 19f5769)

Josef's brief: the mobile experience should be as polished as desktop, "especially opening a book". Polish beats
consistency: where a phone is better served by doing something differently from desktop, it should.

## How it was checked

- **App:** main at 19f5769, run locally on the free scripted AI and the trove_dev_qc database, with the sample books
  seeded.
- **Devices:**
  - Safari on the iOS Simulator: iPhone 17 Pro, iOS 26.5, 402×874 pt.
  - Browser pane with phone emulation at 375×812, 390×844 and 402×874.
- **Motion:** recorded from the simulator's screen (`simctl io recordVideo`) and cut into frame sheets at 6–30 fps.
- **Accounts:**
  - A new member who joins and runs the interview to a shelved book.
  - A reader with an accepted checkout: messages, offered times.
  - An author with a pending request.
- **Not covered:**
  - The live AI's recommendation card. The scripted AI has no reply for it, so the shelf shows "The Librarian is still
    looking" locally.
  - Real push or email delivery.
  - Android.
- **Screenshots:** `docs/qa/mobile/`. `-ios` files come from Safari on the simulator, `-390` files from the emulated
  browser, and the frame sheets read left to right, top to bottom.

**Kind** on each item says who can act on it:

- **Bug fix:** the implementation can fix it as it stands.
- **Redesign:** a layout or interaction problem that needs UI Design to draw the phone version first.
- **Decision:** needs Josef.

---

## Critical

### C1. Opening a book on a phone doesn't feel like opening a book (the reader)

**Kind: Redesign.** This is the item Josef named.

On desktop, a book flies off the shelf, opens about its spine and turns its pages. On a phone (`BookReader`, under
719 px) almost all of that is switched off in code ("There is no flight here").

- **The open is a hard cut.** Frame by frame at 30 fps, the shelf is there, the tapped cover lifts for one frame, and
  on the next frame a finished white card sits in its place. Only the dotted backdrop then fades in, over about 0.3 s.
  No cover grows, nothing opens, and nothing connects the book you tapped to the page you see.
  (`10-reader-open-frames-ios-30fps.jpg`, `32-reader-open-2-ios-6fps.jpg`)
- **It isn't a book.** The reader is a white card inset between the dimmed top bar and the dimmed tab bar, both still
  visible through the dots.
  - The title page has no art at all. The cover you just tapped (lake, mesa, night city…) never appears inside, while
    desktop's title page carries the cover's scene.
  - It reads as a modal form: title, byline, one line of blurb and a red button, then about 40% empty card.
  - (`06-reader-title-ios.jpg`, `07-reader-title-390.jpg`)
- **Pages swap with no motion.** A swipe or a tap on the corner replaces the page instantly; there is no turn, slide or
  curl. Closing is also instant (`onDismiss`, with no flight home). (`31-reader-swipe-turns-ios-8fps.jpg`)
- **Chapter pages are nearly empty.** The reader shows only each chapter's one-line summary, not the chapter text from
  #77, so a phone page is a number, a title, a line and white space. (`09-reader-chapter-390.jpg`)
  - It's the same on desktop, but a full phone screen of white makes it much more visible.
  - Whether the reader should show the chapter body is a product question.

**A direction for the redesign:**

- Make it full-screen on a phone, with no inset card and no visible app chrome behind it.
- The tapped cover grows from its place on the shelf to fill the screen, then opens (or cross-fades) to a title page
  that carries the same scene, as desktop's does.
- Pages move as a horizontal pager, following the finger, with snap and a light curl or slide.
- Use a compact top row (back/close, title, page dots or chapter tabs) and keep "Ask to check out" reachable from
  every page, for example pinned at the foot.
- Closing runs the open in reverse, back to the book's place on the shelf.

### C2. On a phone, the reader can't get back to "Ask to check out"

**Kind: Bug fix.** It can be folded into C1.

Once you leave the title page, nothing visible leads back to it. The "Contents" tab goes to the contents page (page 1),
not the title page; there is no back corner on a phone, only a forward one; and swiping right is undiscoverable. The
page's one action, the red "Ask to check out", is therefore lost the moment someone starts reading, unless they close
and reopen the book. (`08-reader-contents-390.jpg`)

---

## Major

### M1. My book on a phone shows the desktop spread stacked

**Kind: Redesign.** The approved handoff already says "one page at a time" on a phone.

- **Tapping a chapter shows the wrong page first.** The first screen is the left page's compact contents (582 px tall,
  the whole viewport), and the chapter you tapped starts below the fold at y = 730. The highlighted row's number is
  clipped at the left edge. (`16-mybook-chapter-tap-390.jpg`)
- **The chapter text is cramped.** It edits in a fixed 160 px box that scrolls inside the page, about six lines visible
  with nested scrolling, which is a poor place to write. (`17-mybook-chapter-edit-390.jpg`)
- **What it should be:** each page full width, with the chapter's text field growing with its content and the tabs
  sticky at the top.

### M2. The cover chooser can't be reached on a phone

**Kind: Redesign.**

The design pen is hidden under 720 px (`.mb-pen { display: none }`), so a phone user can never change their cover. The
handoff proposed a sheet from below with 3 columns of designs. It was held earlier; it is in scope now that phone
polish is the goal. (`15-mybook-390.jpg`)

### M3. The shelf's first screen is one card, with no library

**Kind: Redesign.**

- At 390×844 the recommendation card is 607 px tall and the "Your book" card 200 px.
- The first shelf starts at y = 975, below the fold, so a first-time viewer sees a single card and none of the books
  the product is about.
- A phone needs a compact hero (cover beside the text, or a much shorter card) with the first shelf peeking above the
  tab bar.
- (`03-shelf-first-screen-ios.jpg`, `18-shelf-new-member-390.jpg`)

### M4. Every new tab is signed out

**Kind: Decision (engineering).**

- The session is kept in `sessionStorage`, so it lives in one browser tab only.
- On an iPhone, the ways back into Trove all open a fresh tab, so every one of them lands on "Welcome back", signed out:
  - an email link (a checkout request, a new message, the reset code);
  - a shared link;
  - Safari reloading an evicted tab.
- Seen directly: opening a Trove link in the simulator signed the member out. (`05-sign-in-ios.jpg`)
- It isn't phone-only, but a phone is where people come back through email. Whether to keep the session in
  `localStorage` or a cookie (with the security trade-off) is a call for Josef.

### M5. After signing in, the shelf opens scrolled down with its top bar hidden

**Kind: Bug fix.**

Seen twice on the iPhone. The keyboard scrolls the sign-in page, and that scroll offset carries over to the shelf,
which lands about 105 pt down with the wordmark, search and avatar off screen. Route changes should start at the top.
(`30-shelf-after-sign-in-scrolled-ios.jpg`)

### M6. Search on a phone

**Kind: Bug fix.**

- **The overlay is see-through.** The page behind shows through it: the shelf hero's "IS STILL LOOKING" and its red
  "Try again" sit behind "Find a story worth opening" and its line, and the two collide.
  (`29-search-overlay-ios.jpg`, `27-search-overlay-390.jpg`)
- **The field isn't focused on open.** In the emulated browser, opening search focused the dialog, not its field, so
  the keyboard needs another tap.
- **The placeholder is cut off** ("Search stories, topics, and pe").
- **The ✕ sits on top of the avatar.**

### M7. Messages read as a document, not a conversation

**Kind: Redesign.**

- The page opens at the top, not at the newest message.
- The book-title band and the 48 px "Messages with Kit Fixcheck" take a third of the screen.
- The last message is cut off, and the composer sits below the fold at y = 954.
- A phone wants a compact header, the newest message in view on arrival, and the composer pinned above the keyboard.
- (`13-messages-390.jpg`)

### M8. Reader header: a focus box on open, and a collision at 393–402 px

**Kind: Bug fix.**

- **A focus box on every open.** When a book opens, focus moves to "Close the book", and on iPhone the focus-visible
  style draws a heavy black box around it every time. (`06-reader-title-ios.jpg`)
- **A collision at 393–402 px.** At these widths (iPhone 15/16/17 Pro) the close button and the tabs share one row
  with no gap: the close ends at x = 168 and "Contents" starts at 169. The Contents underline runs into the close box.
  At 390 they wrap to two rows instead.

---

## Minor (a viewer would notice)

| # | Surface | What's wrong | Screenshot | Kind |
|---|---|---|---|---|
| m1 | Interview top bar | "Leave" is invisible on a phone. `.iv-narrow-only { display: none }` comes after the phone media query in `InterviewPage.css` and wins, so both labels are hidden, leaving an empty, tappable 28 px button. | `19-interview-intro-390.jpg` | Bug fix |
| m2 | Interview notes | The notes peek sticks to the bottom of `main`, not the screen, leaving a 91 px blank strip under it. On a phone the notebook is a single truncated line ("ask: what came after the ho…"), so the "watch it think" moment from the demo is mostly hidden unless the member opens the sheet. | `20-interview-question-390.jpg`, `21-interview-notebook-sheet-390.jpg` | Bug fix (docking), Redesign (notebook prominence) |
| m3 | Join | The dot band takes over half the first screen, and "Create account" is about two screens down. While you type your name, the book that letters it has scrolled off behind the keyboard, so the signature moment is invisible on a phone. A small sticky version of the cover above the fields, or a much shorter band, would keep it in view. | `01-join-ios.jpg`, `02-join-typing-ios.jpg` | Redesign |
| m4 | Tab bar | The current tab can't be seen. It's marked by a 3 px top border that merges with the bar's own 3 px top rule. | `12-checkouts-390.jpg` | Bug fix |
| m5 | Focus rings on touch | Programmatic focus shows its ring on touch: a white box around the shelf hero's headline on load, and the reader's Close box (M8). Headings focused for screen readers shouldn't draw a ring. | `03-shelf-first-screen-ios.jpg` | Bug fix |
| m6 | Sticky hover on iOS | After a swipe in the reader, the contents row under the finger stays in its hover shade. Hover styles need `@media (hover: hover)`. | `31-reader-swipe-turns-ios-8fps.jpg` | Bug fix |
| m7 | Check-out request | The "CHECK OUT" chip sits directly on the 48 px title with no gap. The book's cover is hidden on a phone (`.checkout-book { display: none }`), though it would anchor the page. | `11-checkout-request-390.jpg` | Bug fix (gap), small design call (cover) |
| m8 | Shelf covers | Long author names break mid-word at shelf size ("MARGUERITE OKONKWO-VANDERSLOO / T"). | `33-shelf-cover-name-wrap-ios.jpg` | Bug fix |
| m9 | Shelf rows | Rows swipe sideways but don't snap, so books stop half cut off. The desktop ‹ › buttons remain on a phone, where swiping is the natural gesture. | `04-shelves-ios.jpg` | Bug fix (snap), small design call (arrows) |
| m10 | Titles | Three stacked cards is a good phone adaptation, but the author name on the small white covers is about 5 px and unreadable. "Choose this title" sits right at the screen's edge. | `22-titles-390.jpg` | Bug fix |
| m11 | Tap targets | "← Back to Checkouts" is 20 px tall, and the contact email link on Checkouts 23 px. | `14-meeting-390.jpg`, `12-checkouts-390.jpg` | Bug fix |
| m12 | Meeting | Offering a time takes two steps ("Add this time", then "Save my times"). On a phone each step is a scroll. Otherwise it works well with the native date-time picker. | `14-meeting-390.jpg` | Small design call |
| m13 | Missing book | "Book unavailable", with no line saying why or what to do. | `28-book-unavailable-390.jpg` | Bug fix (copy) |
| m14 | Shelf landing | The page is 55 px taller than the screen, so "Go to the shelf" sits on the edge. | `24-shelf-landing-390.jpg` | Bug fix |

## Works well on a phone (keep)

- **Join and sign in:** the painting book plays in iOS Safari, with the title and name readable. The fields are 52 px
  and 16–17 px type, so iOS doesn't zoom on focus. (`01`, `05`)
- **Interview:** the intro, the question screen and the notebook sheet are a clear phone layout. (`19`–`21`)
- **After the interview:** the stacked titles, the review book and the shelf landing (book centred, neighbours cropped
  at the edges) all hold up. (`22`–`24`)
- **Checkouts:** the list, the meeting page with the native date-time picker, and the shared-times list. (`12`, `14`)
- **Settings and the past-meets empty state.** (`25`, `26`)
- **No sideways scroll** at 375, 390 or 402 on shelf, My book, checkouts, past meets, settings, the reader or messages.

## Redesign items for UI Design (summary)

1. **Opening and reading a book (C1, C2):**
   - a full-screen book on a phone, with a cover-to-title-page open that carries the cover's art;
   - a finger-following pager for page turns, and a matching close;
   - "Ask to check out" reachable from every page.
2. **My book (M1, M2):** one page at a time, chapter text that grows instead of an inner scroll box, sticky tabs, and
   the cover chooser as a bottom sheet.
3. **Shelf first screen (M3):** a compact recommendation or "create your book" hero, with the first shelf visible above
   the tab bar.
4. **Messages (M7):** a chat layout with a compact header, newest message in view, and the composer pinned above the
   keyboard.
5. **Join (m3):** keep the lettered book in view while typing on a phone, and shorten the band.
6. **Interview notebook (m2):** decide how much of the notebook a phone shows while the member answers.
