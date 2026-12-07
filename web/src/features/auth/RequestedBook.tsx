import { useEffect, useState } from "react";
import { api } from "../../api/client";
import type { components } from "../../api/schema";
import { ArtImage } from "../../ui/art/ArtImage";
import { artFor, coverInk } from "../../ui/art/bookArt";
import { BookObject } from "../discovery/BookObject";

// The book a visitor asked to check out, heading the join and code steps so the reason they're here never leaves
// (open browsing, Josef 2026-12-06): on desktop it stands where the join page's own book stood, on its ledge, under its
// title; on a phone it is a small cover beside its title at the head.

export type RequestedBook = components["schemas"]["PublicBookResponse"];

export function useRequestedBook(bookId: string | null): RequestedBook | null | undefined {
  const [book, setBook] = useState<RequestedBook | null | undefined>(bookId ? undefined : null);
  useEffect(() => {
    if (!bookId) {
      setBook(null);
      return;
    }
    let live = true;
    api
      .GET("/books/{book_id}", { params: { path: { book_id: bookId } } })
      .then(({ data }) => live && setBook(data ?? null))
      .catch(() => live && setBook(null));
    return () => {
      live = false;
    };
  }, [bookId]);
  return book;
}

/** The small cover and title, as the phone's head and the join sheet show them. */
export function AskRow({ book }: { book: RequestedBook }) {
  const art = artFor(book.id, book.design);
  return (
    <div className="ask-row">
      <span className="book book-xs ask-row-cover" aria-hidden="true">
        <span className="book-cover" style={coverInk(art)}>
          <ArtImage className="book-art" src={art.cover} />
        </span>
      </span>
      <p className="ask-row-words">
        <span className="ask-row-caption">Ask to check out</span>
        <span className="ask-row-title">{book.title}</span>
      </p>
    </div>
  );
}

/** The book half of the join and code steps for a visitor asking for a book. */
export function AskHalf({ book }: { book: RequestedBook }) {
  return (
    <section className="auth-l auth-l-ask" aria-label={`Asking to check out ${book.title}`}>
      <div className="auth-ask">
        <span className="caption">Ask to check out</span>
        <h2 className="auth-ask-title">{book.title}</h2>
        <p className="auth-ask-by">by {book.author_name}</p>
        {book.blurb && <p className="voice auth-ask-blurb">{book.blurb}</p>}
      </div>
      <div className="auth-stage auth-ask-stage">
        <BookObject
          id={book.id}
          design={book.design}
          book={{ title: book.title, authorName: book.author_name }}
        />
      </div>
      <span className="auth-shelf auth-ask-shelf" aria-hidden="true" />
      <AskRow book={book} />
    </section>
  );
}
