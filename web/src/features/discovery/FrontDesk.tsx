import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import { errorMessage, NO_CONNECTION } from "../../api/errors";
import type { components } from "../../api/schema";
import { ArtImage } from "../../ui/art/ArtImage";
import { artFor, coverInk } from "../../ui/art/bookArt";
import { CoverTitle } from "../../ui/CoverTitle";
import { PageLoading } from "../../ui/Loading";
import { useAuth } from "../auth/AuthProvider";
import { markFinishLater } from "../auth/joinReturn";
import { forgetOwnBook, loadOwnBook, ownBookChanges } from "./bookPreload";

// Under the hero: one shelf block per member, following them through their book (open browsing, docs/design/system.md
// Additions, approved by Josef 2026-12-06): Create your own book, Continue the interview, Finish and shelve, Your book,
// Put it back. Desktop ends each in a white button (the shelved book in the square arrow); a phone ends every state in
// the square arrow, and the whole block is the tap. The one request waiting on the member, if any, sits above it as a
// block of the same kind. Never a count: one request, by name. Signed out, there is no block.

type MyCheckouts = components["schemas"]["MyCheckouts"];
export type BookState = components["schemas"]["MyBookState"]["state"];
type OwnBook = { id: string; design?: string | null; title: string; authorName: string };

/** Who first asked to check out the member's book and is still waiting, or null for no one. */
async function readWaiting(): Promise<string | null> {
  const { data } = await api.GET("/checkouts");
  const lending = (data as MyCheckouts | undefined)?.lending;
  if (!Array.isArray(lending)) return null;
  const first = lending
    .filter((checkout) => checkout.status === "waiting")
    .sort((a, b) => a.created_at.localeCompare(b.created_at))[0];
  return first ? first.reader_name : null;
}

// Read as the shelf opens, alongside the member's book state, rather than after it: the block then comes with the
// page instead of a round trip later. A read is used once, by the block drawn just after it.
const PRELOAD_MS = 10_000;
let preloaded: { at: number; answer: Promise<string | null> } | null = null;

/** Starts reading what the block needs; the shelf calls it as soon as it knows the visitor is a member. Its book is
 *  read afresh, as the block always did (its title may have just changed on My book); the block then uses that read. */
export function preloadFrontDesk(): void {
  preloaded = { at: Date.now(), answer: readWaiting().catch(() => null) };
  void loadOwnBook(0);
}

function takeWaiting(): Promise<string | null> {
  const kept = preloaded && Date.now() - preloaded.at < PRELOAD_MS ? preloaded.answer : null;
  preloaded = null;
  return kept ?? readWaiting().catch(() => null);
}

// What the block last drew, so coming back to the shelf draws it at once and reads it again behind it.
let lastWaiting: string | null | undefined;
let lastOwn: { book: OwnBook | null; changes: number } | undefined;

/** Forgets what the block drew (another member signed in). */
export function forgetFrontDesk(): void {
  lastWaiting = undefined;
  lastOwn = undefined;
  lastWork = undefined;
}

/** undefined while reading. */
function useWaiting(): string | null | undefined {
  const [readerName, setReaderName] = useState<string | null | undefined>(() => lastWaiting);
  useEffect(() => {
    let live = true;
    // It reads on its own and simply stays away if its read fails: the shelf is the page.
    takeWaiting().then((name) => {
      lastWaiting = name;
      if (live) setReaderName(name);
    });
    return () => {
      live = false;
    };
  }, []);
  return readerName;
}

/** The member's own book, for the states that show its cover and title. */
function useOwnBook(wanted: boolean): OwnBook | null | undefined {
  // The book as last drawn, unless it has changed since (My book forgets it then).
  const [book, setBook] = useState<OwnBook | null | undefined>(() =>
    lastOwn && lastOwn.changes === ownBookChanges() ? lastOwn.book : undefined,
  );
  useEffect(() => {
    if (!wanted) return;
    let live = true;
    const changes = ownBookChanges();
    loadOwnBook(PRELOAD_MS).then((mine) => {
      const read =
        mine?.id && mine.title
          ? { id: mine.id, design: mine.design, title: mine.title, authorName: mine.authorName ?? "" }
          : null;
      lastOwn = { book: read, changes };
      if (!live) return;
      // Unchanged, it keeps the object it has, so nothing redraws.
      setBook((now) => (now && read && JSON.stringify(now) === JSON.stringify(read) ? now : read));
    });
    return () => {
      live = false;
    };
  }, [wanted]);
  return book;
}

/** At the reveal there is no book record yet: the block names it by the title chosen, else the first one offered
 *  (none while the titles are still being written), in the chosen design, else one of its own from the member. */
/** Interview work open on a shelved book, in My book's words for each step, and where it happens. */
type InterviewWork = { action: string; to: string };

function interviewWork(
  data: components["schemas"]["InterviewResponse"] | null | undefined,
): InterviewWork | null {
  if (!data) return null;
  // Read-only: GET /interview never draws a question. `next_ready` says one already drawn is waiting (newer API).
  const nextReady = (data as { next_ready?: boolean }).next_ready === true;
  if (data.stage === "done" && nextReady) return { action: "Add to your book", to: "/interview?add" };
  // An adding round with a real answer in it, as My book counts one (apiInterviewClient's stage).
  if (data.stage === "adding" && data.can_finish) return { action: "Continue adding", to: "/interview" };
  if (data.stage === "revising" && data.changes)
    return { action: "Review the proposed changes", to: "/interview" };
  return null;
}

let lastWork: InterviewWork | null | undefined;

/** The interview work beside a shelved book; undefined while reading, null for none. */
function useInterviewWork(wanted: boolean): InterviewWork | null | undefined {
  const [work, setWork] = useState<InterviewWork | null | undefined>(() => (wanted ? lastWork : null));
  useEffect(() => {
    if (!wanted) {
      setWork(null);
      return;
    }
    let live = true;
    api
      .GET("/interview")
      .then(({ data }) => interviewWork(data))
      // A failed read just leaves the block away: the shelf is the page.
      .catch(() => null)
      .then((read) => {
        lastWork = read;
        if (!live) return;
        setWork((now) => (now && read && now.action === read.action && now.to === read.to ? now : read));
      });
    return () => {
      live = false;
    };
  }, [wanted]);
  return work;
}

/** The design the book reveal is showing, kept in the browser under the member and the interview's id ("me"). */
function revealDesign(member: string): string | undefined {
  try {
    const kept = JSON.parse(localStorage.getItem(`trove_reveal:${member}:me`) ?? "{}") as {
      design?: unknown;
    };
    return typeof kept.design === "string" ? kept.design : undefined;
  } catch {
    return undefined;
  }
}

function useRevealBook(wanted: boolean): OwnBook | null | undefined {
  const { user } = useAuth();
  const [book, setBook] = useState<OwnBook | null | undefined>(undefined);
  useEffect(() => {
    if (!wanted || !user) return;
    let live = true;
    api
      .GET("/interview")
      .then(({ data }) => {
        if (!live) return;
        const title = data?.chosen_title ?? data?.titles?.[0]?.title ?? "";
        // Before a design is saved the reveal keeps the one it's showing (BookReveal, this tab): the same cover.
        setBook({
          id: user.id,
          design: data?.design ?? revealDesign(user.id),
          title,
          authorName: user.full_name,
        });
      })
      .catch(() => live && setBook({ id: user.id, title: "", authorName: user.full_name }));
    return () => {
      live = false;
    };
  }, [wanted, user]);
  return book;
}

function Chevron() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <path d="M9 5l7 7-7 7" />
    </svg>
  );
}

// The Librarian's spectacles (LibrarianMarkPlaces, approved by Josef 2026-12-07): the full drawn mark, upright, on
// the block that sends you back to your interview. A paper face in the heavy ink line, on its depth block down-right.
const SPECTACLES_DEPTH =
  "M1.00 38.00L0.20 40.50L0.00 43.00L0.00 57.00L0.20 59.50L1.00 62.00L2.20 64.20L3.80 66.20L9.80 73.20L11.80 74.80L14.00 76.00L16.50 76.80L19.00 77.00L40.00 77.00L42.50 76.80L45.00 76.00L47.20 74.80L49.20 73.20L50.80 71.20L52.00 69.00L52.80 66.50L53.00 64.00L53.00 56.00L57.00 56.00L57.00 57.00L57.20 59.50L58.00 62.00L59.20 64.20L60.80 66.20L66.80 73.20L68.80 74.80L71.00 76.00L73.50 76.80L76.00 77.00L97.00 77.00L99.50 76.80L102.00 76.00L104.20 74.80L106.20 73.20L107.80 71.20L109.00 69.00L109.80 66.50L110.00 64.00L110.00 50.00L109.80 47.50L109.00 45.00L107.80 42.80L106.20 40.80L100.20 33.80L98.20 32.20L96.00 31.00L93.50 30.20L91.00 30.00L70.00 30.00L67.50 30.20L65.00 31.00L62.80 32.20L60.80 33.80L59.20 35.80L58.00 38.00L57.90 38.20L57.60 38.10L57.00 38.00L47.00 38.00L46.83 38.03L43.20 33.80L41.20 32.20L39.00 31.00L36.50 30.20L34.00 30.00L13.00 30.00L10.50 30.20L8.00 31.00L5.80 32.20L3.80 33.80L2.20 35.80ZM103.21 38.66L103.21 38.66L103.21 38.66ZM102.70 37.45L102.70 37.45L102.70 37.45L102.70 37.45ZM91.70 56.00L91.30 56.70L90.80 57.30L90.20 57.80L89.50 58.20L88.80 58.40L88.00 58.50L75.00 58.50L75.00 52.50L75.10 51.70L75.30 51.00L75.70 50.30L76.20 49.70L76.80 49.20L77.50 48.80L78.20 48.60L79.00 48.50L92.00 48.50L92.00 54.50L91.90 55.30ZM18.00 52.50L18.10 51.70L18.30 51.00L18.70 50.30L19.20 49.70L19.80 49.20L20.50 48.80L21.20 48.60L22.00 48.50L35.00 48.50L35.00 54.50L34.90 55.30L34.70 56.00L34.30 56.70L33.80 57.30L33.20 57.80L32.50 58.20L31.80 58.40L31.00 58.50L18.00 58.50Z";
const SPECTACLES_FACE =
  "M10.5 30.2L8.0 31.0L5.8 32.2L3.8 33.8L2.2 35.8L1.0 38.0L0.2 40.5L0.0 43.0L0.0 57.0L0.2 59.5L1.0 62.0L2.2 64.2L3.8 66.2L5.8 67.8L8.0 69.0L10.5 69.8L13.0 70.0L34.0 70.0L36.5 69.8L39.0 69.0L41.2 67.8L43.2 66.2L44.8 64.2L46.0 62.0L46.8 59.5L47.0 57.0L47.0 49.0L57.0 49.0L57.0 57.0L57.2 59.5L58.0 62.0L59.2 64.2L60.8 66.2L62.8 67.8L65.0 69.0L67.5 69.8L70.0 70.0L91.0 70.0L93.5 69.8L96.0 69.0L98.2 67.8L100.2 66.2L101.8 64.2L103.0 62.0L103.8 59.5L104.0 57.0L104.0 43.0L103.8 40.5L103.0 38.0L101.8 35.8L100.2 33.8L98.2 32.2L96.0 31.0L93.5 30.2L91.0 30.0L70.0 30.0L67.5 30.2L65.0 31.0L62.8 32.2L60.8 33.8L59.2 35.8L58.0 38.0L57.9 38.2L57.6 38.1L57.0 38.0L47.0 38.0L46.4 38.1L46.1 38.2L46.0 38.0L44.8 35.8L43.2 33.8L41.2 32.2L39.0 31.0L36.5 30.2L34.0 30.0L13.0 30.0ZM89.5 41.8L90.2 42.2L90.8 42.7L91.3 43.3L91.7 44.0L91.9 44.7L92.0 45.5L92.0 54.5L91.9 55.3L91.7 56.0L91.3 56.7L90.8 57.3L90.2 57.8L89.5 58.2L88.8 58.4L88.0 58.5L73.0 58.5L72.2 58.4L71.5 58.2L70.8 57.8L70.2 57.3L69.7 56.7L69.3 56.0L69.1 55.3L69.0 54.5L69.0 45.5L69.1 44.7L69.3 44.0L69.7 43.3L70.2 42.7L70.8 42.2L71.5 41.8L72.2 41.6L73.0 41.5L88.0 41.5L88.8 41.6ZM32.5 41.8L33.2 42.2L33.8 42.7L34.3 43.3L34.7 44.0L34.9 44.7L35.0 45.5L35.0 54.5L34.9 55.3L34.7 56.0L34.3 56.7L33.8 57.3L33.2 57.8L32.5 58.2L31.8 58.4L31.0 58.5L16.0 58.5L15.2 58.4L14.5 58.2L13.8 57.8L13.2 57.3L12.7 56.7L12.3 56.0L12.1 55.3L12.0 54.5L12.0 45.5L12.1 44.7L12.3 44.0L12.7 43.3L13.2 42.7L13.8 42.2L14.5 41.8L15.2 41.6L16.0 41.5L31.0 41.5L31.8 41.6Z";

function Spectacles() {
  return (
    <span className="blk-spx" aria-hidden="true">
      <svg viewBox="-10 24 140 66" aria-hidden="true">
        <g transform="skewX(-7) translate(12 0)">
          <path className="blk-spx-depth" d={SPECTACLES_DEPTH} fillRule="evenodd" />
          <path className="blk-spx-face" d={SPECTACLES_FACE} fillRule="evenodd" />
        </g>
      </svg>
    </span>
  );
}

function Cover({ book, off }: { book: OwnBook | null | undefined; off?: boolean }) {
  return (
    <span className="book blk-cover" data-off={off || undefined} aria-hidden="true">
      {book ? (
        <span className="book-cover" style={coverInk(artFor(book.id, book.design))}>
          <ArtImage className="book-art" src={artFor(book.id, book.design).cover} />
          {book.title && <CoverTitle title={book.title} />}
          <span className="book-author">{book.authorName}</span>
        </span>
      ) : (
        <span className="book-cover" />
      )}
    </span>
  );
}

/** What the block says and where it leads, by state. `phoneName` is the name on a phone where it differs. */
function blockFor(state: BookState, book: OwnBook | null | undefined) {
  const title = book?.title || "Your book";
  switch (state) {
    case "none":
      return {
        eyebrow: "Your book",
        name: "Not written yet",
        phoneName: "Create your own book",
        action: "Create your own book",
        to: "/interview",
      };
    case "in_progress":
      return {
        eyebrow: "Waiting for you",
        name: "Your interview",
        action: "Continue the interview",
        to: "/interview",
      };
    // Past the questions the book waits at the reveal for a title: the same block as a draft (design, 2026-12-08).
    case "at_reveal":
    case "drafted":
      // The book opens at its review, where "Put it on the shelf" stays the red button.
      return {
        eyebrow: "Your book · not on the shelf",
        name: title,
        action: "Finish and shelve",
        to: "/interview",
        state: { shelve: true },
      };
    case "taken_down":
      return { eyebrow: "Your book · off the shelf", name: title, action: "Put it back", to: null };
    default:
      return { eyebrow: "Your book", name: title, action: null, to: "/my-book" };
  }
}

/** `state`: the member's book state (GET /books/me/state); `onChanged` after the block put the book back. */
export function FrontDesk({ state, onChanged }: { state: BookState; onChanged: () => void }) {
  const waiting = useWaiting();
  const reveal = state === "at_reveal";
  const showsBook = reveal || state === "drafted" || state === "shelved" || state === "taken_down";
  const own = useOwnBook(showsBook && !reveal);
  const revealBook = useRevealBook(reveal);
  const book = reveal ? revealBook : own;
  // A shelved book can have interview work open beside it: the next round drawn, a round going, changes to review.
  const work = useInterviewWork(state === "shelved");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const block = blockFor(state, book);

  async function putBack() {
    setBusy(true);
    setError(null);
    const { response, error: failure } = await api
      .POST("/books/me/put-back")
      .catch(() => ({ response: undefined, error: NO_CONNECTION }));
    setBusy(false);
    if (!response?.ok) return setError(errorMessage(failure));
    forgetOwnBook();
    onChanged();
  }

  // The block's one way on: a link to where it happens, or putting the book back here.
  const label = block.action ?? `Open ${block.name}`;
  const go = block.to ? (
    <Link
      to={block.to}
      state={"state" in block ? block.state : undefined}
      // Starting a book from the shelf, like starting one on joining, can be finished later (QC 2026-12-06).
      onClick={() => state === "none" && markFinishLater(true)}
      className="blk-go"
      data-arrow={block.action ? undefined : true}
      aria-label={label}
    >
      {block.action && <span className="button button-secondary blk-go-words">{block.action}</span>}
      <span className="blk-arrow">
        <Chevron />
      </span>
    </Link>
  ) : (
    <button
      type="button"
      className="blk-go"
      aria-label={label}
      disabled={busy}
      aria-busy={busy || undefined}
      onClick={putBack}
    >
      <span className="button button-secondary blk-go-words">{block.action}</span>
      <span className="blk-arrow">
        <Chevron />
      </span>
    </button>
  );

  // The block comes with the page, whole, rather than pushing the shelves down after it (ui/Loading.tsx).
  // The interview block is read with it, so the two come together and neither pushes the other aside.
  const reading = waiting === undefined || (showsBook && book === undefined) || work === undefined;

  return (
    <div className="front-desk">
      {reading && <PageLoading />}
      {waiting && (
        <section className="blk blk-waiting" aria-label="Waiting on you">
          <span className="blk-tone" aria-hidden="true" />
          <span className="blk-ribbon" aria-hidden="true" />
          <p className="blk-words">
            <span className="blk-eyebrow">Waiting on you</span>
            <b>{waiting} asked to check out your book</b>
          </p>
          <Link to="/checkouts" className="blk-go" aria-label="Review request">
            <span className="button button-secondary blk-go-words">Review request</span>
            <span className="blk-arrow">
              <Chevron />
            </span>
          </Link>
        </section>
      )}
      {/* Its words wait for the book's title, so the block is drawn once, whole; and for the interview block beside
          it, so the two come together. */}
      {(!showsBook || book !== undefined) && work !== undefined && (
        <section className="blk blk-mine" data-state={state} aria-label={block.eyebrow}>
          <span className="blk-tone" aria-hidden="true" />
          {state === "none" ? (
            <span className="blk-blank" aria-hidden="true" />
          ) : state === "in_progress" ? (
            <Spectacles />
          ) : (
            <Cover book={book} off={state === "taken_down"} />
          )}
          <p className="blk-words">
            <span className="blk-eyebrow">{block.eyebrow}</span>
            <b>
              <span className="blk-name-wide">{block.name}</span>
              <span className="blk-name-phone">{block.phoneName ?? block.name}</span>
            </b>
          </p>
          {go}
        </section>
      )}
      {(!showsBook || book !== undefined) && work && (
        // Your interview (ShelfBlocks): the same block a book in progress gets, with My book's words for the step.
        <section className="blk blk-mine blk-interview" data-state="in_progress" aria-label="Your interview">
          <span className="blk-tone" aria-hidden="true" />
          <Spectacles />
          <p className="blk-words">
            <span className="blk-eyebrow">Waiting for you</span>
            <b>Your interview</b>
          </p>
          <Link to={work.to} className="blk-go" aria-label={work.action}>
            <span className="button button-secondary blk-go-words">{work.action}</span>
            <span className="blk-arrow">
              <Chevron />
            </span>
          </Link>
        </section>
      )}
      {error && (
        <p role="alert" className="message message-error">
          <span>!</span>
          <span>{error}</span>
        </p>
      )}
    </div>
  );
}
