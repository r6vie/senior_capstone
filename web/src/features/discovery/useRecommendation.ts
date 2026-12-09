import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../../api/client";
import { errorMessage } from "../../api/errors";
import type { components } from "../../api/schema";

export type Recommendation = components["schemas"]["LibrarianRecommendation"];

/** The Librarian's recommendation, read only when `wanted`: once the member's book is on the shelf. */
// The last recommendation, drawn at once on coming back to the shelf and read again behind it.
let last: Recommendation | null = null;

/** Forgets the recommendation (another member signed in). */
export function forgetRecommendation(): void {
  last = null;
}

export function useRecommendation(wanted = true) {
  const [recommendation, setRecommendation] = useState<Recommendation | null>(() => last);
  const [busy, setBusy] = useState(() => !last);
  const [error, setError] = useState<string | null>(null);
  const generation = useRef(0);

  const load = useCallback(async () => {
    const request = generation.current;
    // Read again under one already drawn: it stays unless the answer differs, and a failed read leaves it.
    const quiet = last !== null;
    if (!quiet) {
      setBusy(true);
      setError(null);
    }
    try {
      const { data, error: failure } = await api.GET("/discovery/recommendation");
      if (request !== generation.current) return;
      if (!data) throw new Error(errorMessage(failure));
      const same = last !== null && JSON.stringify(last) === JSON.stringify(data);
      if (!same) {
        last = data;
        setRecommendation(data);
      }
    } catch (failure) {
      if (request === generation.current && !quiet) {
        setError(failure instanceof Error ? failure.message : "The Librarian couldn’t choose a book.");
      }
    } finally {
      if (request === generation.current) setBusy(false);
    }
  }, []);

  useEffect(() => {
    if (!wanted) return;
    void load();
    return () => {
      generation.current += 1;
    };
  }, [load, wanted]);

  return { recommendation, busy, error, retry: load };
}
