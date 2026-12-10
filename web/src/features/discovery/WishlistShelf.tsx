import { type ReactNode, useLayoutEffect, useRef, useState } from "react";
import type { BookCard } from "./BookReader";

// The Wishlist shelf comes and goes without moving the page (Josef, 2026-12-09: "I dont want the page behind me to
// jump, the shelf can fade in"). It is last in the library, so arriving it only fades in below everything. Going, it
// fades out and then closes up smoothly, so a page scrolled to its foot glides up instead of jumping. While a book is
// open, nothing leaves: a book taken off the Wishlist keeps its place (the open book flies home to it) until the book
// is closed, and then it fades out of the row.

const FADE_IN_MS = 280;
const FADE_OUT_MS = 180;
const CLOSE_UP_MS = 420;

const still = () => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;

/** The live books, with any book that has left kept at its place: after the book it stood after. */
function keepingLeft(shown: BookCard[], live: BookCard[]): BookCard[] {
  const here = new Set(live.map((book) => book.id));
  const next = [...live];
  shown.forEach((book, index) => {
    if (here.has(book.id)) return;
    const before = shown[index - 1];
    next.splice(before ? next.findIndex((each) => each.id === before.id) + 1 : 0, 0, book);
  });
  return next;
}

export function WishlistShelf({
  books,
  holding,
  children,
}: {
  books: BookCard[];
  /** A book is open: books taken off wait for it to close. */
  holding: boolean;
  children: (shown: BookCard[]) => ReactNode;
}) {
  const [shown, setShown] = useState(books);
  const wrap = useRef<HTMLDivElement>(null);
  const going = useRef<Animation[]>([]);
  const arrived = useRef(books.length > 0);
  // Read by the effects that follow the live books, which run for a change of books, not of what is drawn.
  const drawn = useRef(shown);
  drawn.current = shown;

  useLayoutEffect(() => {
    const shown = drawn.current;
    const kept = keepingLeft(shown, books);
    if (holding || kept.length === books.length) {
      if (kept.length !== shown.length || kept.some((book, index) => book.id !== shown[index]?.id))
        setShown(kept);
      return;
    }
    // Books to let go of: fade them (or the whole shelf, when none stays), then remove them.
    const element = wrap.current;
    if (!element || still() || typeof element.animate !== "function") {
      setShown(books);
      return;
    }
    for (const animation of going.current) animation.cancel();
    if (books.length === 0) {
      const above = getComputedStyle(element).marginTop;
      const fade = element.animate([{ opacity: 1 }, { opacity: 0 }], {
        duration: FADE_OUT_MS,
        easing: "ease-out",
        fill: "forwards",
      });
      going.current = [fade];
      fade.finished.then(
        () => {
          // Closes up by its own height and the space above it (ShelfPage.css, .shelves), so removing it moves nothing.
          element.style.overflow = "hidden";
          const close = element.animate(
            [
              { height: `${element.offsetHeight}px`, marginTop: above, opacity: 0 },
              { height: "0px", marginTop: "0px", opacity: 0 },
            ],
            { duration: CLOSE_UP_MS, easing: "cubic-bezier(0.3, 0, 0.3, 1)", fill: "forwards" },
          );
          going.current = [close];
          close.finished.then(
            () => setShown([]),
            () => undefined,
          );
        },
        () => undefined,
      );
      return;
    }
    const leaving = new Set(
      shown.filter((book) => !books.some((each) => each.id === book.id)).map((b) => b.id),
    );
    const covers = [...element.querySelectorAll<HTMLElement>(".shelf-books > .book")];
    const fades = shown
      .map((book, index) => (leaving.has(book.id) ? covers[index] : null))
      .filter((cover): cover is HTMLElement => Boolean(cover))
      .map((cover) =>
        cover.animate([{ opacity: 1 }, { opacity: 0 }], {
          duration: FADE_OUT_MS,
          easing: "ease-out",
          fill: "forwards",
        }),
      );
    going.current = fades;
    Promise.all(fades.map((fade) => fade.finished)).then(
      () => {
        for (const fade of fades) fade.cancel();
        setShown(books);
      },
      () => undefined,
    );
  }, [books, holding]);

  // Fades in as it arrives (not when the page opens with it there: then it is simply part of the page).
  useLayoutEffect(() => {
    const element = wrap.current;
    if (shown.length === 0) {
      arrived.current = false;
      return;
    }
    if (arrived.current || !element) return;
    arrived.current = true;
    for (const animation of going.current) animation.cancel();
    going.current = [];
    element.style.removeProperty("overflow");
    if (still() || typeof element.animate !== "function") return;
    element.animate([{ opacity: 0 }, { opacity: 1 }], { duration: FADE_IN_MS, easing: "ease-out" });
  }, [shown.length]);

  // Coming back while it was going: it stops going and is simply there again.
  useLayoutEffect(() => {
    if (books.length === 0 || going.current.length === 0) return;
    const element = wrap.current;
    if (!element || drawn.current.length === 0) return;
    const whole = going.current.some(
      (animation) => (animation.effect as KeyframeEffect | null)?.target === element,
    );
    if (!whole) return;
    for (const animation of going.current) animation.cancel();
    going.current = [];
    element.style.removeProperty("overflow");
  }, [books.length]);

  if (shown.length === 0) return null;
  return (
    <div ref={wrap} className="wishlist-shelf">
      {children(shown)}
    </div>
  );
}
