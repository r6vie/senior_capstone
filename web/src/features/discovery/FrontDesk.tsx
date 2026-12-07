import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import { errorMessage, NO_CONNECTION } from "../../api/errors";
import type { components } from "../../api/schema";
import { ArtImage } from "../../ui/art/ArtImage";
import { artFor, coverInk } from "../../ui/art/bookArt";
import { markFinishLater } from "../auth/joinReturn";
import { forgetOwnBook } from "./bookPreload";

// Under the hero: one shelf block per member, following them through their book (open browsing, docs/design/system.md
// Additions, approved by Josef 2026-12-06): Create your own book, Continue the interview, Finish and shelve, Your book,
// Put it back. Desktop ends each in a white button (the shelved book in the square arrow); a phone ends every state in
// the square arrow, and the whole block is the tap. The one request waiting on the member, if any, sits above it as a
// block of the same kind. Never a count: one request, by name. Signed out, there is no block.

type MyCheckouts = components["schemas"]["MyCheckouts"];
type MyBook = components["schemas"]["MyBookResponse"];
export type BookState = components["schemas"]["MyBookState"]["state"];
type OwnBook = { id: string; design?: string | null; title: string };

function useWaiting(): string | null {
  const [readerName, setReaderName] = useState<string | null>(null);
  useEffect(() => {
    let live = true;
    // It reads on its own and simply stays away if its read fails: the shelf is the page.
    api
      .GET("/checkouts")
      .then(({ data }) => {
        const lending = (data as MyCheckouts | undefined)?.lending;
        if (!live || !Array.isArray(lending)) return;
        const first = lending
          .filter((checkout) => checkout.status === "waiting")
          .sort((a, b) => a.created_at.localeCompare(b.created_at))[0];
        setReaderName(first ? first.reader_name : null);
      })
      .catch(() => undefined);
    return () => {
      live = false;
    };
  }, []);
  return readerName;
}

/** The member's own book, for the states that show its cover and title. */
function useOwnBook(wanted: boolean): OwnBook | null | undefined {
  const [book, setBook] = useState<OwnBook | null | undefined>(undefined);
  useEffect(() => {
    if (!wanted) return;
    let live = true;
    api
      .GET("/books/me")
      .then(({ data }) => {
        if (!live) return;
        const mine = data as MyBook | null | undefined;
        setBook(mine?.title ? { id: mine.id, design: mine.design, title: mine.title } : null);
      })
      .catch(() => live && setBook(null));
    return () => {
      live = false;
    };
  }, [wanted]);
  return book;
}

function Chevron() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <path d="M9 5l7 7-7 7" />
    </svg>
  );
}

/** A fountain-pen nib, tilted as if writing, in the book's own 3px ink edge: an ink barrel, a white nib and one
 *  breather hole (ShelfBlocks, option D). */
function Pen() {
  return (
    <span className="blk-pen" aria-hidden="true">
      <svg viewBox="0 0 40 72" aria-hidden="true">
        <rect className="blk-pen-barrel" x="10" y="1" width="20" height="17" rx="3" />
        <path className="blk-pen-nib" d="M11 17h18v3c0 6 6 12 6 19L20 70 5 39c0-7 6-13 6-19z" />
        <circle className="blk-pen-barrel" cx="20" cy="40" r="2.6" />
      </svg>
    </span>
  );
}

function Cover({ book, off }: { book: OwnBook | null | undefined; off?: boolean }) {
  return (
    <span className="book book-xs blk-cover" data-off={off || undefined} aria-hidden="true">
      {book ? (
        <span className="book-cover" style={coverInk(artFor(book.id, book.design))}>
          <ArtImage className="book-art" src={artFor(book.id, book.design).cover} />
        </span>
      ) : (
        <span className="book-cover" />
      )}
    </span>
  );
}

/** What the block says and where it leads, by state. `phoneName` is the name on a phone where it differs. */
function blockFor(state: BookState, book: OwnBook | null | undefined) {
  const title = book?.title ?? "Your book";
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
  const showsBook = state === "drafted" || state === "shelved" || state === "taken_down";
  const book = useOwnBook(showsBook);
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

  return (
    <div className="front-desk">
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
      {/* Its words wait for the book's title, so the block is drawn once, whole. */}
      {(!showsBook || book !== undefined) && (
        <section className="blk blk-mine" data-state={state} aria-label={block.eyebrow}>
          <span className="blk-tone" aria-hidden="true" />
          {state === "none" ? (
            <span className="blk-blank" aria-hidden="true" />
          ) : state === "in_progress" ? (
            <Pen />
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
      {error && (
        <p role="alert" className="message message-error">
          <span>!</span>
          <span>{error}</span>
        </p>
      )}
    </div>
  );
}
