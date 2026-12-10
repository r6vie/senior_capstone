import { useEffect, useSyncExternalStore } from "react";
import { api } from "../../api/client";
import type { BookCard } from "./BookReader";

// The signed-in member's bookmarks (docs/design/decisions.md, 2026-12-09): their cards, newest first, for the
// Bookmarks shelf, and the ribbon on each bookmarked cover. Private to the member; one copy for the whole tab, so
// a bookmark made in the open book shows on every cover at once.

type State = { member: string | null; loaded: boolean; books: BookCard[]; ids: ReadonlySet<string> };

let state: State = { member: null, loaded: false, books: [], ids: new Set() };
const listeners = new Set<() => void>();
let loading: Promise<void> | null = null;

function set(next: Partial<State>): void {
  state = { ...state, ...next };
  if (next.books) state.ids = new Set(next.books.map((book) => book.id));
  for (const listener of listeners) listener();
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

/** Reads the member's bookmarks, once per member (again only when `fresh`). A visitor has none. */
export function loadBookmarks(member: string | null, fresh = false): Promise<void> {
  if (member !== state.member) {
    loading = null;
    set({ member, loaded: false, books: [] });
  }
  if (!member) return Promise.resolve();
  if (loading && !fresh) return loading;
  loading = (async () => {
    try {
      const { data } = await api.GET("/books/bookmarks");
      // Signed out or someone else signed in meanwhile: this answer is theirs no longer.
      if (state.member !== member) return;
      if (data) set({ loaded: true, books: data.books });
      else loading = null;
    } catch {
      // Unreachable: no ribbons for now, and the next screen that asks reads them again.
      loading = null;
    }
  })();
  return loading;
}

/** Forgets the bookmarks read (tests; the next screen reads them again). */
export function forgetBookmarks(): void {
  loading = null;
  state = { member: null, loaded: false, books: [], ids: new Set() };
}

/** Loads the member's bookmarks and keeps a component up to date with them. */
export function useBookmarks(member: string | null): State {
  useEffect(() => {
    void loadBookmarks(member);
  }, [member]);
  return useSyncExternalStore(subscribe, () => state);
}

/** Whether this book carries the member's ribbon. */
export function useBookmarked(id: string): boolean {
  return useSyncExternalStore(subscribe, () => state.ids.has(id));
}

/** Bookmarks or unbookmarks the book: shown at once, put back if the server says no. */
export async function setBookmarked(book: BookCard, on: boolean): Promise<boolean> {
  const before = state.books;
  set({
    books: on
      ? [book, ...before.filter((each) => each.id !== book.id)]
      : before.filter((each) => each.id !== book.id),
  });
  const params = { params: { path: { book_id: book.id } } };
  const { response } = on
    ? await api.PUT("/books/{book_id}/bookmark", params)
    : await api.DELETE("/books/{book_id}/bookmark", params);
  if (response.ok) return true;
  set({ books: before });
  return false;
}
