import { type CSSProperties, useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../../api/client";
import { type PageErrorKind, pageErrorKind, requestRef } from "../../api/errors";
import type { components } from "../../api/schema";
import { artFor } from "../../ui/art/bookArt";
import { ErrorPage } from "../../ui/ErrorPage";
import { useNarrow } from "../../ui/useNarrow";
import { usePageTitle } from "../../ui/usePageTitle";
import { BookObject } from "../discovery/BookObject";
import { BACK, CheckoutLoading } from "./CheckoutRoom";
import { PERSON } from "./Rail";
import { type Blocked, BlockedStart, refusal, refusedAs, Start } from "./Start";
import "./Checkout.css";

// Check out on a book (board CheckoutStart, S1–S8): the checkout's own page, before it exists. The record is made
// only by Ask to check out, so nothing reaches the author before that. If the reader has checked this book out
// before, the new checkout continues that conversation on its page (F7).

type Book = components["schemas"]["PublicBookResponse"];
type BookState = components["schemas"]["MyBookState"]["state"];
/** Finished, for the own-book gate (Josef, 2026-12-08): on the shelf, or taken down since. */
const FINISHED: BookState[] = ["shelved", "taken_down"];

export function CheckOutPage() {
  const { bookId = "" } = useParams();
  const navigate = useNavigate();
  const narrow = useNarrow();
  const [book, setBook] = useState<Book | null>(null);
  const [blocked, setBlocked] = useState<Blocked | null>(null);
  const [own, setOwn] = useState<BookState | null>();
  const [failed, setFailed] = useState<{ kind: PageErrorKind; ref: string | null } | null>(null);
  // A book that can't be checked out (S5, S6, the own-book gate) is named alone: the tab mustn't offer what the page refuses.
  usePageTitle(book ? (blocked ? book.title : `Check out ${book.title}`) : "Check out a book");

  const load = useCallback(async () => {
    setFailed(null);
    try {
      const [{ data, error, response }, opening, mine] = await Promise.all([
        api.GET("/books/{book_id}", { params: { path: { book_id: bookId } } }),
        api.GET("/checkouts/for-book/{book_id}", { params: { path: { book_id: bookId } } }),
        api.GET("/books/me/state"),
      ]);
      if (!data) return setFailed({ kind: pageErrorKind(error, response), ref: requestRef(response) });
      setBook(data);
      // Unclaimed and sample books have no member to meet (S6).
      if (!data.can_check_out) return setBlocked("unavailable");
      const open = opening.data;
      if (!open) {
        // Your own book, or (the API's backstop) no book of your own.
        if (opening.response.status === 409) return setBlocked(refusal(opening.error) ?? "unavailable");
        return setFailed({
          kind: pageErrorKind(opening.error, opening.response),
          ref: requestRef(opening.response),
        });
      }
      if (open.checkout_id && open.open) return navigate(`/checkouts/${open.checkout_id}`, { replace: true });
      // A finished book of your own comes before a new checkout (Josef, 2026-12-08); an open one still opens.
      // The API says so in `refused`; the state also says which way on the gate offers.
      setOwn(mine.data?.state);
      if (mine.data && !FINISHED.includes(mine.data.state)) return setBlocked("own_book");
      const refused = refusedAs(open.refused);
      if (refused) return setBlocked(refused);
      // Checked out before: the new one starts on that page, under a New checkout rule.
      if (open.checkout_id) navigate(`/checkouts/${open.checkout_id}?again=1`, { replace: true });
    } catch {
      setFailed({ kind: "offline", ref: null });
    }
  }, [bookId, navigate]);

  useEffect(() => {
    void load();
  }, [load]);

  if (failed) return <ErrorPage kind={failed.kind} refId={failed.ref} onRetry={() => void load()} />;
  if (!book) return <CheckoutLoading />;

  const art = artFor(book.id, book.design);
  const start = blocked ? (
    <BlockedStart
      kind={blocked}
      name={book.author_name}
      own={own}
      book={{ id: book.id, title: book.title }}
    />
  ) : (
    <Start
      bookId={book.id}
      authorName={book.author_name}
      narrow={narrow}
      onSent={(id) => navigate(`/checkouts/${id}`, { replace: true })}
      onBlocked={(kind) => {
        // Refused for want of a book: read where it stands now, not at load.
        if (kind === "own_book") setOwn(undefined);
        setBlocked(kind);
      }}
    />
  );
  if (narrow) {
    return (
      <div className="cp cp-phone">
        <div className="cp-ph" style={{ "--fc": art.halo } as CSSProperties}>
          <Link
            className="cp-ph-back"
            to={`/books/${encodeURIComponent(book.id)}`}
            aria-label="Back to the book"
          >
            {BACK}
          </Link>
          <span className="cp-ph-t">
            <b>{book.title}</b>
            <span>{book.author_name}</span>
          </span>
        </div>
        <div className="cp-r">{start}</div>
      </div>
    );
  }
  return (
    <div className="cp">
      <div className="cp-l">
        <Link className="cp-back" to="/checkouts">
          {BACK}
          Checkouts
        </Link>
        <div className="cd cd-title">
          <h1 className="cd-t">{book.title}</h1>
          <p className="cd-n">
            {PERSON}
            {book.author_name}
          </p>
        </div>
        <div className="rl-book" style={{ "--fc": art.halo } as CSSProperties}>
          <span className="rl-floor" aria-hidden="true" />
          <span className="rl-stand">
            <BookObject
              id={book.id}
              design={book.design}
              book={{ title: book.title, authorName: book.author_name }}
            />
          </span>
        </div>
      </div>
      <div className="cp-r">
        <div className="th-hd">
          <b>Messages</b>
          <span className="th-who">{book.author_name}</span>
        </div>
        {start}
      </div>
    </div>
  );
}
