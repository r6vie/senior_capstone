import { useEffect, useRef, useState } from "react";
import { api } from "./client";

// Whether the Librarian (the AI) can answer, from GET /status: public, never calls the AI itself, and cached for a
// few seconds on both ends, so reading it often costs nothing (ai-away contract, 2026-12-07).

export type LibrarianStatus = "ok" | "away";

/** The Librarian's status now; null when the API couldn't be reached, which says nothing either way. */
export async function librarianStatus(): Promise<LibrarianStatus | null> {
  try {
    const { data } = await api.GET("/status");
    return data?.librarian ?? null;
  } catch {
    return null;
  }
}

/** How often a page waiting on the Librarian looks again. */
export const STATUS_EVERY_MS = 20_000;

/** Calls `look` now and every STATUS_EVERY_MS while `active`, and again when the tab comes back into view. A hidden tab
 *  doesn't ask. */
function useLooking(active: boolean, look: () => void, firstMs = 0) {
  const latest = useRef(look);
  latest.current = look;
  useEffect(() => {
    if (!active) return;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const run = () => {
      timer = setTimeout(run, STATUS_EVERY_MS);
      if (!document.hidden) latest.current();
    };
    timer = setTimeout(run, firstMs);
    const onVisible = () => {
      if (!document.hidden) latest.current();
    };
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [active, firstMs]);
}

/** Whether the Librarian is away, read as soon as `watching` turns on and again while it stays on (the search field
 *  while it is open). Not knowing counts as here: the dozing Librarian shows only on a real "away". */
export function useLibrarianAway(watching: boolean): boolean {
  const [away, setAway] = useState(false);
  const live = useRef(true);
  useEffect(() => {
    live.current = true;
    return () => {
      live.current = false;
    };
  }, []);
  useLooking(watching, () => {
    librarianStatus().then((status) => {
      if (live.current && status) setAway(status === "away");
    });
  });
  return away;
}

/** While `waiting`, looks for the Librarian's return: first after `firstMs` (the 503's Retry-After, when it gave one),
 *  then every STATUS_EVERY_MS. Calls `onBack` once, the first time /status says "ok". */
export function useWhenBack(waiting: boolean, onBack: () => void, firstMs: number | null = null) {
  const back = useRef(onBack);
  back.current = onBack;
  const called = useRef(false);
  // A reply landing after the wait ended (or the page left) changes nothing.
  const still = useRef(waiting);
  useEffect(() => {
    still.current = waiting;
    if (waiting) called.current = false;
    return () => {
      still.current = false;
    };
  }, [waiting]);
  useLooking(
    waiting,
    () => {
      librarianStatus().then((status) => {
        if (status !== "ok" || called.current || !still.current) return;
        called.current = true;
        back.current();
      });
    },
    firstMs ?? STATUS_EVERY_MS,
  );
}
