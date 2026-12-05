import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import type { components } from "../../api/schema";
import { ArtImage } from "../../ui/art/ArtImage";
import { artFor, coverInk } from "../../ui/art/bookArt";

// Under the Librarian's cover: the shelf blocks (docs/design/system.md, Additions, "Shelf blocks", approved by Josef
// 2026-12-05). Once the member's interview has started, "Your book" and "Your interview" both show, on one line on
// desktop; a phone shows "Your book" only (Josef, 2026-12-05). The one request waiting on the member, if any, sits
// above them as a block of the same kind. Never a count: one request, by name.

type MyCheckouts = components["schemas"]["MyCheckouts"];
type MyBook = components["schemas"]["MyBookResponse"];

interface Desk {
  waiting: { readerName: string } | null;
  book: { id: string; design?: string | null; title: string; authorName: string } | null | undefined;
}

function useDesk(): Desk {
  const [desk, setDesk] = useState<Desk>({ waiting: null, book: undefined });
  useEffect(() => {
    let live = true;
    // Each block reads on its own and simply stays away if its read fails: the shelf is the page.
    api
      .GET("/checkouts")
      .then(({ data }) => {
        const lending = (data as MyCheckouts | undefined)?.lending;
        if (!live || !Array.isArray(lending)) return;
        const first = lending
          .filter((checkout) => checkout.status === "waiting")
          .sort((a, b) => a.created_at.localeCompare(b.created_at))[0];
        setDesk((now) => ({ ...now, waiting: first ? { readerName: first.reader_name } : null }));
      })
      .catch(() => undefined);
    api
      .GET("/books/me")
      .then(({ data, response }) => {
        if (!live) return;
        const book = data as MyBook | undefined;
        // A failed read isn't "no book": the block stays away rather than say "In progress" to an author.
        if (response?.status !== 404 && !response?.ok) return;
        if (response?.status === 404 || !book?.title) setDesk((now) => ({ ...now, book: null }));
        else
          setDesk((now) => ({
            ...now,
            book: { id: book.id, design: book.design, title: book.title, authorName: book.author_name },
          }));
      })
      .catch(() => undefined);
    return () => {
      live = false;
    };
  }, []);
  return desk;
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

/** `underway`: the member is mid-interview with no book yet (the shelf's recommendation says so); undefined until
 *  that is known, so a block never shows and then goes. */
export function FrontDesk({ underway }: { underway?: boolean }) {
  const desk = useDesk();
  const { waiting } = desk;
  // The interview has started once there is a book, or once the recommendation says it is under way.
  const book = desk.book === null && underway === undefined ? undefined : desk.book;
  const started = book ? true : book === null ? Boolean(underway) : undefined;
  if (!waiting && !started) return null;
  return (
    <div className="front-desk">
      {waiting && (
        <section className="blk blk-waiting" aria-label="Waiting on you">
          <span className="blk-tone" aria-hidden="true" />
          <span className="blk-ribbon" aria-hidden="true" />
          <p className="blk-words">
            <span className="blk-eyebrow">Waiting on you</span>
            <b>{waiting.readerName} asked to check out your book</b>
          </p>
          <Link to="/checkouts" className="button button-secondary">
            Review request
          </Link>
        </section>
      )}
      {started && (
        <section className="blk blk-book" aria-label="Your book">
          <span className="blk-tone" aria-hidden="true" />
          <span className="book book-xs blk-cover" aria-hidden="true">
            {book ? (
              <span className="book-cover" style={coverInk(artFor(book.id, book.design))}>
                <ArtImage className="book-art" src={artFor(book.id, book.design).cover} />
              </span>
            ) : (
              <span className="book-cover" />
            )}
          </span>
          <p className="blk-words">
            <span className="blk-eyebrow">Your book</span>
            <b>{book ? book.title : "In progress"}</b>
          </p>
          <Link
            to={book ? "/my-book" : "/interview"}
            className="blk-arrow"
            aria-label={book ? `Open ${book.title}` : "Continue your book"}
          >
            <Chevron />
          </Link>
        </section>
      )}
      {started && (
        <section className="blk blk-interview" aria-label="Your interview">
          <span className="blk-tone" aria-hidden="true" />
          <Pen />
          <p className="blk-words">
            <span className="blk-eyebrow">Waiting for you</span>
            <b>Your interview</b>
          </p>
          <Link to="/interview" className="button button-secondary">
            Continue the interview
          </Link>
        </section>
      )}
    </div>
  );
}
