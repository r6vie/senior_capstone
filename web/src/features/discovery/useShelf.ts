import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../../api/client";
import {
  BUSY_LINE,
  errorMessage,
  type PageErrorKind,
  pageErrorKind,
  requestRef,
  retryAfterMs,
} from "../../api/errors";
import type { BookCard } from "./BookReader";
import { forgetFrontDesk } from "./FrontDesk";
import { forgetBookState } from "./usePick";
import { forgetRecommendation } from "./useRecommendation";

// The shelf as it was last drawn, kept while the tab is open: coming back home draws it at once, as it was, and reads
// it again quietly, changing only what changed (Josef, 2026-12-08: going back home is instant).
let remembered: { books: BookCard[]; next: string | null } | null = null;
let rememberedFor: string | null | undefined;

/** Forgets what the shelf remembers when someone else signs in: their shelf, book and recommendation differ. */
export function rememberShelfFor(member: string | null): void {
  if (member === rememberedFor) return;
  rememberedFor = member;
  forgetShelf();
}

/** Forgets the shelf, its book state, recommendation and the block under the band. */
export function forgetShelf(): void {
  remembered = null;
  forgetBookState();
  forgetRecommendation();
  forgetFrontDesk();
}

/** A fresh first page laid over the books already drawn: unchanged books keep their objects (nothing redraws), later
 *  pages stay. */
function mergeFirstPage(current: BookCard[], fresh: BookCard[]): BookCard[] {
  if (current.length === 0) return fresh;
  const before = new Map(current.map((book) => [book.id, book]));
  const first = fresh.map((book) => {
    const kept = before.get(book.id);
    return kept && JSON.stringify(kept) === JSON.stringify(book) ? kept : book;
  });
  const ids = new Set(first.map((book) => book.id));
  const rest = current.slice(fresh.length).filter((book) => !ids.has(book.id));
  const merged = [...first, ...rest];
  return merged.length === current.length && merged.every((book, at) => book === current[at])
    ? current
    : merged;
}

export function useShelf() {
  const [books, setBooks] = useState<BookCard[]>(() => remembered?.books ?? []);
  const [next, setNext] = useState<string | null>(() => remembered?.next ?? null);
  const [busy, setBusy] = useState(() => !remembered);
  const [error, setError] = useState<string | null>(null);
  // Why the shelf couldn't load at all (not busy), for the page's one error page.
  const [failed, setFailed] = useState<{ kind: PageErrorKind; ref: string | null } | null>(null);
  const generation = useRef(0);
  const pending = useRef(false);
  const retry = useRef<ReturnType<typeof setTimeout>>(undefined);

  const shown = useRef(books);
  shown.current = books;

  const load = useCallback(async (after?: string) => {
    if (pending.current) return;
    pending.current = true;
    const request = generation.current;
    // Reading again under a shelf already drawn: it stays as it is, and a failed read leaves it so.
    const quiet = !after && shown.current.length > 0;
    if (!quiet) {
      setBusy(true);
      setError(null);
      setFailed(null);
    }
    try {
      // A request that never got an answer rejects: no connection.
      const answer = await api
        .GET("/books", { params: { query: { limit: 20, ...(after ? { after } : {}) } } })
        .catch(() => null);
      if (request !== generation.current) return;
      if (!answer) {
        if (quiet) return;
        setFailed({ kind: "offline", ref: null });
        throw new Error("Couldn’t load the shelf. Please try again.");
      }
      const { data, error: failure, response } = answer;
      if (!data && quiet) return;
      if (!data && response?.status === 429) {
        // Busy: say so, and try again on our own once the wait it asked for is over.
        const wait = retryAfterMs(response);
        clearTimeout(retry.current);
        if (wait !== null) retry.current = setTimeout(() => void load(after), wait);
        throw new Error(BUSY_LINE);
      }
      if (!data) {
        setFailed({ kind: pageErrorKind(failure, response), ref: requestRef(response) });
        throw new Error(errorMessage(failure));
      }
      const more = !after && shown.current.length > data.books.length;
      setBooks((current) => {
        if (!after) return mergeFirstPage(current, data.books);
        const combined = [...current, ...data.books];
        return [...new Map(combined.map((book) => [book.id, book])).values()];
      });
      // Later pages already drawn keep their place in the list.
      if (!more) setNext(data.next);
    } catch (failure) {
      if (request === generation.current) {
        setError(failure instanceof Error ? failure.message : "Couldn’t load the shelf. Please try again.");
      }
    } finally {
      if (request === generation.current) {
        pending.current = false;
        setBusy(false);
      }
    }
  }, []);

  useEffect(() => {
    pending.current = false;
    void load();
    return () => {
      generation.current += 1;
      clearTimeout(retry.current);
    };
  }, [load]);

  useEffect(() => {
    if (books.length > 0) remembered = { books, next };
  }, [books, next]);

  return { books, next, busy, error, failed, loadMore: () => load(next ?? undefined) };
}
