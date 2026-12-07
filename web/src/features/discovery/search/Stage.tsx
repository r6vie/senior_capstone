import { type CSSProperties, useEffect, useLayoutEffect, useRef, useState } from "react";
import { reducedMotion } from "../../interview/librarian/pen";
import { BookObject } from "../BookObject";
import type { BookCard } from "../BookReader";
import { leaving, type Place, transformOf } from "./hand";

// The books of the search, each one element for as long as it is on screen, so it travels from place to place
// rather than fading out in one and in at another (system.md, "Motion, everywhere"). Only transform and opacity move.
// A book arriving rises from below its place; a book leaving drops by 42% of its height under tone, then goes.

export type StagedBook = {
  card: BookCard;
  place: Place;
  /** How this book moves to its place now: the CSS transition for its transform. */
  motion?: string;
  /** Waits before moving, so a row of books moves one after another. */
  delay?: number;
};

const ENTER_MS = 260;
const LEAVE_MS = 200;
/** The app's travel curve (system.md: one arc per book). */
export const TRAVEL = "cubic-bezier(0.2, 0.8, 0.2, 1)";

type Shown = StagedBook & { state: "enter" | "here" | "leave" };

export function Stage({
  books,
  width,
  deal = 0,
  onOpen,
  label,
}: {
  books: StagedBook[];
  /** The hand's cover width: every book is drawn at it, then scaled by its place. */
  width: number;
  /** Arriving books wait this long first, as the hand is dealt after the field opens. */
  deal?: number;
  onOpen?: (card: BookCard, element: HTMLElement) => void;
  label?: string;
}) {
  const [shown, setShown] = useState<Shown[]>(() => books.map((book) => ({ ...book, state: "enter" })));
  const timers = useRef(new Map<string, ReturnType<typeof setTimeout>>());

  useLayoutEffect(() => {
    setShown((now) => {
      const wanted = new Map(books.map((book) => [book.card.id, book]));
      const kept: Shown[] = [];
      for (const book of now) {
        const next = wanted.get(book.card.id);
        if (next) {
          kept.push({ ...next, state: book.state === "leave" ? "here" : book.state });
          wanted.delete(book.card.id);
        } else if (book.state !== "leave") {
          kept.push({ ...book, state: "leave", place: leaving(book.place, width), delay: 0 });
        } else kept.push(book);
      }
      for (const book of wanted.values()) kept.push({ ...book, state: "enter" });
      return kept;
    });
  }, [books, width]);

  // Arrivals start below their place, then rise to it on the next frame; departures go once they've dropped.
  useEffect(() => {
    const entering = shown.filter((book) => book.state === "enter");
    if (entering.length) {
      const frame = requestAnimationFrame(() =>
        requestAnimationFrame(() =>
          setShown((now) => now.map((book) => (book.state === "enter" ? { ...book, state: "here" } : book))),
        ),
      );
      return () => cancelAnimationFrame(frame);
    }
  }, [shown]);
  useEffect(() => {
    for (const book of shown) {
      if (book.state !== "leave" || timers.current.has(book.card.id)) continue;
      const id = book.card.id;
      timers.current.set(
        id,
        setTimeout(() => {
          timers.current.delete(id);
          setShown((now) => now.filter((other) => !(other.card.id === id && other.state === "leave")));
        }, LEAVE_MS + 40),
      );
    }
    for (const [id, timer] of timers.current) {
      if (!shown.some((book) => book.card.id === id && book.state === "leave")) {
        clearTimeout(timer);
        timers.current.delete(id);
      }
    }
  }, [shown]);
  useEffect(() => {
    const kept = timers.current;
    return () => {
      for (const timer of kept.values()) clearTimeout(timer);
    };
  }, []);

  const still = reducedMotion();
  return (
    <section className="sh-stage" aria-label={label}>
      {shown.map((book) => {
        const place = book.state === "enter" ? leaving(book.place, width) : book.place;
        const gone = book.state !== "here";
        const transition = still
          ? `opacity 150ms ease`
          : book.state === "enter"
            ? "none"
            : book.state === "leave"
              ? `transform ${LEAVE_MS}ms ${TRAVEL}, opacity ${LEAVE_MS}ms ease, --tone ${LEAVE_MS}ms ease`
              : `${book.motion ?? `transform ${ENTER_MS}ms ${TRAVEL}`}, opacity ${ENTER_MS}ms ease`;
        const style = {
          transform: transformOf(place),
          zIndex: place.z,
          opacity: gone ? 0 : 1,
          transition,
          transitionDelay: book.state === "here" ? `${(book.delay ?? 0) + deal}ms` : "0ms",
          "--sh-bs": width / 176,
          "--tone": Math.min(1, place.tone),
        } as CSSProperties;
        return (
          <div
            className="sh-book"
            key={book.card.id}
            style={style}
            data-id={book.card.id}
            data-leaving={book.state === "leave" || undefined}
          >
            <button
              type="button"
              className="sh-book-open"
              aria-label={`${book.card.title}, by ${book.card.author_name}`}
              tabIndex={book.state === "here" ? 0 : -1}
              onClick={(event) => onOpen?.(book.card, event.currentTarget)}
            >
              <BookObject
                id={book.card.id}
                design={book.card.design}
                book={{ title: book.card.title, authorName: book.card.author_name }}
              />
              <span className="sh-tone" aria-hidden="true" />
            </button>
          </div>
        );
      })}
    </section>
  );
}
