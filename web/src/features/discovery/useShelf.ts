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

export function useShelf() {
  const [books, setBooks] = useState<BookCard[]>([]);
  const [next, setNext] = useState<string | null>(null);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState<string | null>(null);
  // Why the shelf couldn't load at all (not busy), for the page's one error page.
  const [failed, setFailed] = useState<{ kind: PageErrorKind; ref: string | null } | null>(null);
  const generation = useRef(0);
  const pending = useRef(false);
  const retry = useRef<ReturnType<typeof setTimeout>>(undefined);

  const load = useCallback(async (after?: string) => {
    if (pending.current) return;
    pending.current = true;
    const request = generation.current;
    setBusy(true);
    setError(null);
    setFailed(null);
    try {
      // A request that never got an answer rejects: no connection.
      const answer = await api
        .GET("/books", { params: { query: { limit: 20, ...(after ? { after } : {}) } } })
        .catch(() => null);
      if (request !== generation.current) return;
      if (!answer) {
        setFailed({ kind: "offline", ref: null });
        throw new Error("Couldn’t load the shelf. Please try again.");
      }
      const { data, error: failure, response } = answer;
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
      setBooks((current) => {
        const combined = after ? [...current, ...data.books] : data.books;
        return [...new Map(combined.map((book) => [book.id, book])).values()];
      });
      setNext(data.next);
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

  return { books, next, busy, error, failed, loadMore: () => load(next ?? undefined) };
}
