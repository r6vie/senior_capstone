import { useState } from "react";
import { useAuth } from "../auth/AuthProvider";
import type { BookCard } from "./BookReader";
import { setBookmarked, useBookmarks } from "./bookmarks";
import "./Bookmarks.css";

/** The open book's bookmark, which members see as their Wishlist (Josef, 2026-12-09; the code keeps "bookmark"): a
 *  square beside Ask to check out, the ribbon outlined, filled once bookmarked (docs/design/decisions.md,
 *  2026-12-09). The only place a book is bookmarked or its bookmark removed. A signed-in member's only: never on their
 *  own book (the caller leaves it out) and never to a visitor. `worded`: a book that can't be checked out (unclaimed,
 *  or a sample) has no Ask to check out, and the button stands alone with its word, "Wishlist". */
export function BookmarkButton({
  book,
  initially,
  worded,
}: {
  book: BookCard;
  initially?: boolean;
  worded?: boolean;
}) {
  const { user } = useAuth();
  const marks = useBookmarks(user?.id ?? null);
  const [busy, setBusy] = useState(false);
  if (!user) return null;
  // Until the member's bookmarks have loaded, the book's own answer says.
  const on = marks.loaded ? marks.ids.has(book.id) : Boolean(initially);
  const name = on ? "On your wishlist" : "Wishlist";
  return (
    <span className="bookmark">
      <button
        type="button"
        className={worded ? "bookmark-button bookmark-worded" : "bookmark-button"}
        aria-label="Wishlist"
        aria-pressed={on}
        disabled={busy}
        onClick={async () => {
          setBusy(true);
          const card: BookCard = {
            id: book.id,
            title: book.title,
            author_name: book.author_name,
            cover_style: book.cover_style,
            design: book.design,
            blurb: book.blurb,
            unclaimed: book.unclaimed,
            can_check_out: book.can_check_out,
          };
          await setBookmarked(card, !on);
          setBusy(false);
        }}
      >
        <svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">
          <path d="M6 3h12v18l-6-5-6 5z" />
        </svg>
        {worded && <span aria-hidden="true">Wishlist</span>}
      </button>
      {/* The name stays Wishlist and aria-pressed says whether it is: the tip is for the eye only. The worded
          button says its word itself, and its ribbon fills. */}
      {!worded && (
        <span className="bookmark-tip" aria-hidden="true">
          {name}
        </span>
      )}
    </span>
  );
}

/** The ribbon a bookmarked book's cover carries, standing out of its top edge: only its member sees it, and it does
 *  nothing (decisions.md, 2026-12-09). Drawn by the cover's own component (BookObject, HeroBook). */
export function BookRibbon() {
  return (
    <svg className="book-ribbon" viewBox="0 0 24 36" aria-hidden="true" focusable="false">
      <path d="M1 1H23V35L12 26.5L1 35Z" />
    </svg>
  );
}
