import { useEffect, useState } from "react";
import { api } from "../../../api/client";
import type { BookCard } from "../BookReader";
import { loadOwnBook } from "../bookPreload";

// Every book on the shelf, so whatever the word match or the Librarian names is already in hand: a pick carries
// only ids. Fetched once per page load, in shelf order, without the member's own book (it never appears in search).

/** Enough pages for any shelf a single Librarian call can read (about 150 books). */
const MAX_PAGES = 4;

let kept: Promise<BookCard[]> | null = null;

async function fetchCatalog(): Promise<BookCard[]> {
  const books: BookCard[] = [];
  let after: string | undefined;
  for (let page = 0; page < MAX_PAGES; page++) {
    const { data } = await api.GET("/books", {
      params: { query: { limit: 50, ...(after ? { after } : {}) } },
    });
    if (!data) break;
    books.push(...data.books);
    if (!data.next) break;
    after = data.next;
  }
  const own = await loadOwnBook();
  return books.filter((book) => book.id !== own?.id);
}

export function loadCatalog(): Promise<BookCard[]> {
  if (!kept) {
    kept = fetchCatalog();
    kept.catch(() => {
      kept = null;
    });
  }
  return kept;
}

/** Forgets the catalog, so the next search reads the shelf again (and each test starts from nothing). */
export function forgetCatalog(): void {
  kept = null;
}

export function useCatalog(active: boolean): BookCard[] {
  const [books, setBooks] = useState<BookCard[]>([]);
  useEffect(() => {
    if (!active) return;
    let live = true;
    loadCatalog()
      .then((found) => {
        if (live) setBooks(found);
      })
      .catch(() => undefined);
    return () => {
      live = false;
    };
  }, [active]);
  return books;
}
