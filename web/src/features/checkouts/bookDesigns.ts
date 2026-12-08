import { useEffect, useState } from "react";
import { api } from "../../api/client";

// A checkout names its book but not the cover its author chose, so the screens look each one up once. Until it's
// known the cover waits (a wrong painting would flash); a book that's gone keeps the art from its id.

const known = new Map<string, string | null>();
const pending = new Map<string, Promise<void>>();

function fetchDesign(id: string): Promise<void> {
  let request = pending.get(id);
  if (!request) {
    request = api
      .GET("/books/{book_id}", { params: { path: { book_id: id } } })
      .then(({ data }) => {
        known.set(id, data?.design ?? null);
      })
      .catch(() => {
        known.set(id, null);
      })
      .finally(() => pending.delete(id));
    pending.set(id, request);
  }
  return request;
}

/** Each book's design (null: the art from its id), or undefined while it's being looked up. */
export function useDesigns(ids: (string | null | undefined)[]): Map<string, string | null> {
  const key = [...new Set(ids.filter((id): id is string => Boolean(id)))].sort().join("|");
  const [, rerender] = useState(0);
  useEffect(() => {
    if (!key) return;
    let live = true;
    const missing = key.split("|").filter((id) => !known.has(id));
    if (!missing.length) return;
    Promise.all(missing.map(fetchDesign)).then(() => {
      if (live) rerender((n) => n + 1);
    });
    return () => {
      live = false;
    };
  }, [key]);
  return known;
}

/** For tests: forget every looked-up design. */
export function forgetDesigns() {
  known.clear();
  pending.clear();
}
