import { useEffect, useState } from "react";
import { errorMessage } from "../../api/errors";
import type { components } from "../../api/schema";
import { artFor, artReady, loadArt } from "../../ui/art/bookArt";
import { useAuth } from "../auth/AuthProvider";
import { loadBook, loadedBook, loadedOwnBook, loadOwnBook } from "./bookPreload";

type PublicBook = components["schemas"]["PublicBookResponse"];

/** What an open book needs, for the spread on desktop and the pages on a phone alike: the book (from an earlier
 *  preload when there is one), its art decoded, and whether it is the member's own. */
export function useReaderBook(bookId: string, design: string | null | undefined, example?: PublicBook) {
  const [book, setBook] = useState<PublicBook | null>(() => example ?? loadedBook(bookId));
  // The same art as the book's cover on the shelf: its cover while it is closed, its title page once open.
  const art = artFor(bookId, design ?? book?.design);
  // Its art decoded before it opens, so no picture comes in mid-flight (loaded ahead with the book on the shelf).
  const [artLoaded, setArtLoaded] = useState(() => artReady(art));
  useEffect(() => {
    let stale = false;
    loadArt(art).then(() => {
      if (!stale) setArtLoaded(true);
    });
    return () => {
      stale = true;
    };
  }, [art]);
  const [error, setError] = useState<string | null>(null);
  const [missing, setMissing] = useState(false);
  const [attempt, setAttempt] = useState(0);
  // A visitor has no book of their own.
  const { user, loading: signingIn } = useAuth();
  const visitor = !signingIn && !user;
  const [ownBook, setOwnBook] = useState<{ id: string | null } | null>(() => loadedOwnBook());

  // A retry (attempt > 0) fetches again rather than reusing the failed answer.
  useEffect(() => {
    if (example) return;
    let stale = false;
    setError(null);
    setMissing(false);
    loadBook(bookId, attempt > 0)
      .then(({ data, error: failure, response }) => {
        if (stale) return;
        if (data) setBook(data);
        else if (response.status === 404) setMissing(true);
        else setError(errorMessage(failure));
      })
      .catch(() => {
        if (!stale) setError("Couldn’t load this book. Please try again.");
      });
    return () => {
      stale = true;
    };
  }, [bookId, example, attempt]);

  useEffect(() => {
    if (example || signingIn) return;
    if (visitor) {
      setOwnBook({ id: null });
      return;
    }
    let stale = false;
    // Only to tell the member's own book apart: its button is My book, not Ask to check out.
    loadOwnBook().then((known) => {
      if (!stale && known) setOwnBook(known);
    });
    return () => {
      stale = true;
    };
  }, [example, signingIn, visitor]);

  return {
    book,
    art,
    artLoaded,
    error,
    missing,
    ownBook,
    retry: () => setAttempt((value) => value + 1),
  };
}
