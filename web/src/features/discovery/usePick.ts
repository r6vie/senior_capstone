import { useCallback, useEffect, useState } from "react";
import { api } from "../../api/client";
import { BUSY_LINE, errorMessage, retryAfterMs } from "../../api/errors";
import type { components } from "../../api/schema";
import type { BookState } from "./FrontDesk";

export type Pick = components["schemas"]["LibrariansPick"];

// The library's general pick (Josef, 2026-12-07): for visitors and for members whose book isn't on the shelf, one
// shelved book for everyone for the week, chosen without an AI call, with a quote from its own chapters fixed for the
// week. It is read once a page load: coming back to the shelf from another page keeps it.
let kept: Promise<Pick> | null = null;
// Its answer once it has come, so the shelf drawn again has it from the first frame rather than a promise later.
let keptAnswer: Pick | null = null;

/** Too many requests: the hero says so, and the pick is asked for again after `wait`. */
class Busy extends Error {
  constructor(readonly wait: number | null) {
    super(BUSY_LINE);
  }
}

function fetchPick(): Promise<Pick> {
  return api.GET("/discovery/pick").then(({ data, error, response }) => {
    if (!data && response?.status === 429) throw new Busy(retryAfterMs(response));
    if (!data) throw new Error(errorMessage(error));
    return data;
  });
}

export function usePick(wanted: boolean) {
  const [pick, setPick] = useState<Pick | null>(() => (wanted ? keptAnswer : null));
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (!wanted) return;
    let live = true;
    if (!kept || attempt > 0) kept = fetchPick();
    const asked = kept;
    let again: ReturnType<typeof setTimeout> | undefined;
    setError(null);
    setBusy(false);
    asked
      .then((answer) => {
        if (kept === asked) keptAnswer = answer;
        if (live) setPick((now) => (now && JSON.stringify(now) === JSON.stringify(answer) ? now : answer));
      })
      .catch((failure: unknown) => {
        if (kept === asked) kept = null;
        if (!live) return;
        setError(failure instanceof Error ? failure.message : "The Librarian couldn’t choose a book.");
        if (failure instanceof Busy) {
          setBusy(true);
          if (failure.wait !== null) again = setTimeout(() => setAttempt((value) => value + 1), failure.wait);
        }
      });
    return () => {
      live = false;
      clearTimeout(again);
    };
  }, [wanted, attempt]);

  return { pick, error, busy, retry: useCallback(() => setAttempt((value) => value + 1), []) };
}

/** The member's book state, which decides the shelf block and whether the hero is the pick or a recommendation.
 *  undefined while it is being read; null if the read failed (the shelf then shows the pick and no block). */
let lastState: BookState | null | undefined;

/** Forgets the member's book state (another member signed in). */
export function forgetBookState(): void {
  lastState = undefined;
}

export function useBookState(wanted: boolean) {
  // The last state read is drawn at once on coming back, and read again behind it.
  const [state, setState] = useState<BookState | null | undefined>(() => (wanted ? lastState : undefined));
  const [attempt, setAttempt] = useState(0);
  // biome-ignore lint/correctness/useExhaustiveDependencies: a new attempt is what reads it again
  useEffect(() => {
    if (!wanted) return;
    let live = true;
    api
      .GET("/books/me/state")
      .then(({ data }) => {
        const read = data?.state ?? (lastState !== undefined ? lastState : null);
        lastState = read;
        if (live) setState(read);
      })
      .catch(() => live && setState((now) => (now === undefined ? null : now)));
    return () => {
      live = false;
    };
  }, [wanted, attempt]);
  return { state, reload: useCallback(() => setAttempt((value) => value + 1), []) };
}

/** Forgets the kept pick, so each test starts from nothing. */
export function forgetPick(): void {
  kept = null;
  keptAnswer = null;
}
