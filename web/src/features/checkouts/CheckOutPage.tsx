import { type FormEvent, useCallback, useEffect, useId, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../../api/client";
import { errorMessage, NO_CONNECTION } from "../../api/errors";
import type { components } from "../../api/schema";
import { ArtImage } from "../../ui/art/ArtImage";
import { artFor, coverInk } from "../../ui/art/bookArt";
import { Button } from "../../ui/Button";
import { PageLoading } from "../../ui/Loading";
import { useAuth } from "../auth/AuthProvider";
import { BookObject } from "../discovery/BookObject";
import { searchSeed } from "../discovery/searchSeed";
import { MAX_CARD, ReaderCardEditor, ReaderCardView } from "./ReaderCard";
import "./Checkouts.css";
import { usePageTitle } from "../../ui/usePageTitle";

// Checking out a book (plan item C1, docs/trove.md §6): the reader card is the note to the author (open browsing,
// Josef 2026-12-06), then one red button. The book page (D1) links here with the book's id; a visitor who joined to ask
// lands here too. Once sent, the card stays on the page as the author will see it.

type Book = components["schemas"]["PublicBookResponse"];

export function CheckOutPage() {
  const { bookId = "" } = useParams();
  const hintId = useId();
  const { user } = useAuth();
  const [book, setBook] = useState<Book | null>(null);
  usePageTitle(book ? `Check out ${book.title}` : "Check out a book");
  const [missing, setMissing] = useState(false);
  const [failed, setFailed] = useState(false);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sent, setSent] = useState(false);
  // The Librarian's question is open or drafting: Ask waits for the card (QC 2026-12-06).
  const [helping, setHelping] = useState(false);
  const onHelping = useCallback((open: boolean) => {
    setHelping(open);
    // A stale "write your card" line has no place under the Librarian's question.
    if (open) setError(null);
  }, []);

  const load = useCallback(() => {
    let stale = false;
    setFailed(false);
    api
      .GET("/books/{book_id}", { params: { path: { book_id: bookId } } })
      .then(({ data, response }) => {
        if (stale) return;
        if (data) setBook(data);
        // Only a real "not found" means the book isn't there; anything else is worth another try.
        else if (response.status === 404) setMissing(true);
        else setFailed(true);
      })
      .catch(() => {
        if (!stale) setFailed(true);
      });
    return () => {
      stale = true;
    };
  }, [bookId]);

  useEffect(() => load(), [load]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!note.trim() || note.length > MAX_CARD || helping) return;
    setBusy(true);
    setError(null);
    const { data, error: failure } = await api
      .POST("/checkouts", { body: { book_id: bookId, card: note.trim() } })
      .catch(() => ({ data: undefined, error: NO_CONNECTION }));
    setBusy(false);
    if (!data) return setError(errorMessage(failure));
    setNote(data.card);
    setSent(true);
  }

  if (failed && !book) {
    return (
      <main className="shell-page checkouts-page">
        <h1 className="page-title">Check out a book</h1>
        <p role="alert" className="message message-error">
          <span>!</span>
          <span>
            We couldn't load this book.{" "}
            <Button variant="quiet" onClick={() => load()}>
              Try again
            </Button>
          </span>
        </p>
      </main>
    );
  }
  // A book whose author hasn't joined can't be checked out (Josef, 2026-12-07): say so before a card is written,
  // not with a refusal after it is sent.
  if (missing || book?.unclaimed) {
    return (
      <main className="shell-page checkouts-page">
        <h1 className="page-title">Check out a book</h1>
        <div className="empty">
          <h3>This book isn't available right now.</h3>
          <p>
            <Link to="/">Back to the shelf</Link>
          </p>
        </div>
      </main>
    );
  }

  if (!book) {
    return (
      <main className="shell-page checkouts-page" aria-busy="true">
        <PageLoading />
      </main>
    );
  }

  // The author's first name, upright in the card's placeholder; the member's own name heads the card.
  const authorFirst = book.author_name.split(" ")[0] ?? book.author_name;
  const name = user ? `${user.first_name} ${user.last_name}`.trim() : "";
  return (
    <main className="shell-page page-rail checkouts-page">
      {/* On a wide screen the head holds the left rail, with the book itself under it (docs/design/system.md
          Additions, "Wide pages"). */}
      <header className="page-rail-head">
        <span className="book book-xs checkout-mini" aria-hidden="true">
          <span className="book-cover" style={coverInk(artFor(book.id, book.design))}>
            <ArtImage className="book-art" src={artFor(book.id, book.design).cover} />
          </span>
        </span>
        <span className="caption">Check out</span>
        <h1 className="page-title checkout-book-title">{book.title}</h1>
        <p className="checkout-byline">by {book.author_name}</p>
        {book.blurb && <p className="voice checkout-blurb">{book.blurb}</p>}
        <div className="checkout-book">
          <BookObject
            id={book.id}
            design={book.design}
            book={{ title: book.title, authorName: book.author_name }}
          />
        </div>
      </header>

      {sent ? (
        <div className="stack checkout-form checkout-sent">
          <ReaderCardView text={note} name={name} />
          <p className="voice checkout-sent-line" role="status">
            Sent. {authorFirst} has a week to answer.
          </p>
          <p>
            <Link to="/" className="button button-quiet">
              Back to the shelf
            </Link>
          </p>
        </div>
      ) : (
        <form onSubmit={submit} className="stack checkout-form">
          <ReaderCardEditor
            bookId={book.id}
            authorFirst={authorFirst}
            name={name}
            value={note}
            seed={searchSeed(book.id)}
            invalid={Boolean(error)}
            describedBy={error ? hintId : undefined}
            onChange={(value) => {
              setNote(value);
              setError(null);
            }}
            onHelping={onHelping}
          />
          {error && (
            <p id={hintId} role="alert" className="message message-error">
              <span>!</span>
              <span>{error}</span>
            </p>
          )}
          <div className="checkout-submit">
            <Button
              type="submit"
              disabled={busy || helping || !note.trim() || note.length > MAX_CARD}
              aria-busy={busy}
            >
              Ask to check out
            </Button>
          </div>
        </form>
      )}
    </main>
  );
}
