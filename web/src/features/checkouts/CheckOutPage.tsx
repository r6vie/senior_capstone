import { type CSSProperties, useCallback, useEffect, useId, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../../api/client";
import { errorMessage, NO_CONNECTION } from "../../api/errors";
import type { components } from "../../api/schema";
import { artFor } from "../../ui/art/bookArt";
import type { ExpressionName } from "../../ui/rig";
import { LibrarianRig } from "../../ui/rig";
import { useNarrow } from "../../ui/useNarrow";
import { usePageTitle } from "../../ui/usePageTitle";
import { BookObject } from "../discovery/BookObject";
import { BACK, CheckoutLoading } from "./CheckoutRoom";
import { PERSON } from "./Rail";
import { firstName } from "./useCheckout";
import "./Checkout.css";

// Starting a checkout (board CheckoutStart, S1–S8): pressing Ask to check out opens the checkout's own page. The
// Librarian writes a start from the author's chapters (and the reader's own book, if any) for the reader to make
// their own; sending lands on the checkout, waiting for an answer, with the box still open.

type Book = components["schemas"]["PublicBookResponse"];

/** A start that hasn't come in this long is given up on (S1). */
export const START_WAIT_MS = 15_000;
export const MAX_NOTE = 1000;
const OPEN_LIMIT = 3;

type Phase = "writing" | "ready" | "failed" | "own";
type Blocked = "full" | "unavailable" | null;

export function CheckOutPage() {
  const { bookId = "" } = useParams();
  const navigate = useNavigate();
  const narrow = useNarrow();
  const [book, setBook] = useState<Book | null>(null);
  const [blocked, setBlocked] = useState<Blocked>(null);
  const [failed, setFailed] = useState(false);
  usePageTitle(book ? `Check out ${book.title}` : "Check out a book");

  const load = useCallback(async () => {
    setFailed(false);
    try {
      const [{ data, response }, { data: mine }] = await Promise.all([
        api.GET("/books/{book_id}", { params: { path: { book_id: bookId } } }),
        api.GET("/checkouts"),
      ]);
      if (!data) {
        if (response.status === 404) setBlocked("unavailable");
        else setFailed(true);
        return;
      }
      setBook(data);
      const open = (mine?.reading ?? []).filter(
        (item) => item.status === "waiting" || item.status === "accepted",
      );
      // Already checked out: that checkout is the page.
      const same = open.find((item) => item.book_id === bookId);
      if (same) return navigate(`/checkouts/${same.id}`, { replace: true });
      if (data.unclaimed) setBlocked("unavailable");
      else if (open.length >= OPEN_LIMIT) setBlocked("full");
    } catch {
      setFailed(true);
    }
  }, [bookId, navigate]);

  useEffect(() => {
    void load();
  }, [load]);

  if (failed) {
    return (
      <div className="shell-page cp-gone">
        <p className="cp-gone-h">We couldn't load this book.</p>
        <button type="button" className="button button-secondary" onClick={() => void load()}>
          Try again
        </button>
      </div>
    );
  }
  if (blocked) return <Blocked kind={blocked} name={book ? firstName(book.author_name) : null} />;
  if (!book) return <CheckoutLoading />;

  const art = artFor(book.id, book.design);
  const start = <Start book={book} narrow={narrow} onBlocked={setBlocked} />;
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

function Start({
  book,
  narrow,
  onBlocked,
}: {
  book: Book;
  narrow: boolean;
  onBlocked: (kind: Blocked) => void;
}) {
  const navigate = useNavigate();
  const name = firstName(book.author_name);
  const [phase, setPhase] = useState<Phase>("writing");
  const [note, setNote] = useState("");
  const [chapter, setChapter] = useState<string | null>(null);
  const [shown, setShown] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const [expression, setExpression] = useState<ExpressionName>("read");
  const asked = useRef(0);
  const box = useRef<HTMLTextAreaElement>(null);
  const titleId = useId();

  const ask = useCallback(
    async (avoid: string[]) => {
      const mine = ++asked.current;
      setPhase("writing");
      setExpression("read");
      setProblem(null);
      const timer = window.setTimeout(() => {
        if (mine !== asked.current) return;
        asked.current++;
        setPhase("failed");
        setExpression("listen");
      }, START_WAIT_MS);
      try {
        const { data } = await api.POST("/checkouts/start-note", {
          body: { book_id: book.id, avoid: avoid.slice(-3) },
        });
        if (mine !== asked.current) return;
        window.clearTimeout(timer);
        if (!data) {
          setPhase("failed");
          setExpression("listen");
          return;
        }
        setNote(data.note);
        setChapter(data.chapter_title);
        setShown([...avoid, data.note]);
        setPhase("ready");
        setExpression("nod");
      } catch {
        if (mine !== asked.current) return;
        window.clearTimeout(timer);
        setPhase("failed");
        setExpression("listen");
      }
    },
    [book.id],
  );

  // biome-ignore lint/correctness/useExhaustiveDependencies: one start when the page opens
  useEffect(() => {
    void ask([]);
    return () => {
      asked.current++;
    };
  }, []);

  function writeOwn() {
    asked.current++;
    setPhase("own");
    setNote("");
    setExpression("listen");
    requestAnimationFrame(() => box.current?.focus());
  }

  async function send() {
    const card = note.trim();
    if (!card || card.length > MAX_NOTE) return;
    setBusy(true);
    setProblem(null);
    try {
      const { data, error, response } = await api.POST("/checkouts", { body: { book_id: book.id, card } });
      setBusy(false);
      if (data) return navigate(`/checkouts/${data.id}`, { replace: true });
      const said = errorMessage(error);
      if (response.status === 409 && /open checkouts/i.test(said)) return onBlocked("full");
      if (/isn't available|hasn't joined/i.test(said)) return onBlocked("unavailable");
      setProblem(said);
    } catch {
      setBusy(false);
      setProblem(errorMessage(NO_CONNECTION));
    }
  }

  const sub =
    phase === "writing"
      ? `Writing you a start from ${name}'s chapters`
      : phase === "ready"
        ? chapter
          ? `I've started one from ${name}'s chapter “${chapter}”. Make it yours.`
          : "I've started one. Make it yours."
        : phase === "failed"
          ? "I couldn't write a start just now."
          : `What would you like to learn from ${name}?`;

  return (
    <section className="st" aria-labelledby={titleId}>
      <div className="st-who">
        <span className="st-mark">
          <LibrarianRig expression={expression} then="listen" floor />
        </span>
        <p className="st-name">The Librarian</p>
        <h2 id={titleId} className="st-say">
          Tell {name} what you'd like to learn.
        </h2>
      </div>
      <ol className="st-path">
        <li className="st-step" data-on="true">
          <span className="st-node">1</span>
          <div className="st-body">
            <p className="st-h">Your note</p>
            <p className="st-sub" role="status">
              {sub}
              {phase === "writing" && (
                <span className="st-dots" aria-hidden="true">
                  <i />
                  <i />
                  <i />
                </span>
              )}
            </p>
            <div className="st-box">
              {phase === "writing" ? (
                <div className="st-lines" aria-hidden="true">
                  <i />
                  <i />
                  <i />
                </div>
              ) : (
                <textarea
                  ref={box}
                  className="st-in"
                  rows={narrow ? 6 : 4}
                  value={note}
                  maxLength={MAX_NOTE}
                  aria-label={`Your note to ${name}`}
                  placeholder={`Write to ${name}`}
                  onChange={(event) => {
                    setNote(event.target.value);
                    if (phase !== "own" && phase !== "ready") setPhase("own");
                  }}
                />
              )}
              <div className="st-foot">
                {phase === "writing" && (
                  <button type="button" className="button button-quiet" onClick={writeOwn}>
                    Write my own
                  </button>
                )}
                {phase === "ready" && (
                  <button type="button" className="button button-quiet" onClick={() => void ask(shown)}>
                    Try another
                  </button>
                )}
                {(phase === "own" || phase === "failed") && (
                  <button type="button" className="button button-quiet" onClick={() => void ask(shown)}>
                    Ask the Librarian for a start
                  </button>
                )}
                <button
                  type="button"
                  className="button button-primary"
                  disabled={phase === "writing" || !note.trim() || busy}
                  aria-busy={busy || undefined}
                  onClick={send}
                >
                  Ask to check out
                </button>
              </div>
            </div>
            {problem && (
              <p role="alert" className="cd-err">
                {problem}
              </p>
            )}
          </div>
        </li>
        <li className="st-step">
          <span className="st-node">2</span>
          <div className="st-body">
            <p className="st-h">{name} says yes</p>
            <p className="st-sub">{name} answers here, in this conversation.</p>
          </div>
        </li>
        <li className="st-step">
          <span className="st-node">3</span>
          <div className="st-body">
            <p className="st-h">You pick half an hour</p>
            <p className="st-sub">Inside the times {name} is free, then you talk.</p>
          </div>
        </li>
      </ol>
    </section>
  );
}

/** S5, S6: the Librarian says why there's no checkout to start. */
function Blocked({ kind, name }: { kind: "full" | "unavailable"; name: string | null }) {
  return (
    <div className="shell-page st-blocked">
      <span className="st-mark">
        <LibrarianRig expression={kind === "full" ? "curious" : "away"} floor />
      </span>
      <p className="st-name">The Librarian</p>
      {kind === "full" ? (
        <>
          <h1 className="st-say">You have three checkouts open.</h1>
          <p className="st-why">When one of them ends, {name ? `${name}'s` : "this"} book will be here.</p>
          <Link className="button button-secondary" to="/checkouts">
            See my checkouts
          </Link>
        </>
      ) : (
        <>
          <h1 className="st-say">This book isn't available right now.</h1>
          <Link className="button button-secondary" to="/">
            Back to the shelf
          </Link>
        </>
      )}
    </div>
  );
}
