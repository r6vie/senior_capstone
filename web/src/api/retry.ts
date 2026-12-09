// A read that meets the API mid-restart (a 503 while the database reconnects, or no answer at all for a moment) is
// tried again quietly before any error page shows: about three more tries over some three seconds, sooner or later as
// the server's Retry-After says (Josef 2026-12-08: a recommended book opened while the API restarted showed "Something
// broke"). Only reads: a write is never sent twice on its own.

/** The waits before each retry when the server doesn't say. */
const BACKOFF_MS = [500, 1000, 1500];
/** A Retry-After longer than this isn't a blip: the error shows rather than the page hanging on. */
const LONGEST_WAIT_MS = 3000;
/** The code of a 503 that means the Librarian (the AI) is away: shown as such at once, never retried here. */
const AI_UNAVAILABLE = "ai_unavailable";

const READS = new Set(["GET", "HEAD"]);

function sleep(ms: number, signal: AbortSignal | null): Promise<void> {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) {
      reject(signal.reason);
      return;
    }
    const timer = setTimeout(() => {
      signal?.removeEventListener("abort", stop);
      resolve();
    }, ms);
    const stop = () => {
      clearTimeout(timer);
      reject(signal?.reason);
    };
    signal?.addEventListener("abort", stop, { once: true });
  });
}

/** Seconds or an HTTP date, in ms from now; null if absent or unreadable. */
function retryAfter(response: Response): number | null {
  const value = response.headers.get("Retry-After");
  if (!value) return null;
  const seconds = Number(value);
  if (Number.isFinite(seconds)) return Math.max(0, seconds * 1000);
  const at = Date.parse(value);
  return Number.isNaN(at) ? null : Math.max(0, at - Date.now());
}

async function isAiAway(response: Response): Promise<boolean> {
  try {
    const body = (await response.clone().json()) as { code?: unknown };
    return body?.code === AI_UNAVAILABLE;
  } catch {
    return false;
  }
}

/** Wraps a fetch so reads ride out a brief 503 or network blip; anything else passes straight through. */
export function withQuietRetries(
  fetcher: (request: Request) => Promise<Response>,
): (request: Request) => Promise<Response> {
  return async (request) => {
    if (!READS.has(request.method)) return fetcher(request);
    for (let attempt = 0; ; attempt++) {
      const last = attempt >= BACKOFF_MS.length;
      let wait = BACKOFF_MS[attempt] ?? 0;
      try {
        // A fresh copy each time: a Request is read once.
        const response = await fetcher(attempt === 0 ? request : new Request(request));
        if (response.status !== 503 || last || (await isAiAway(response))) return response;
        const asked = retryAfter(response);
        if (asked !== null) {
          if (asked > LONGEST_WAIT_MS) return response;
          wait = asked;
        }
      } catch (error) {
        // Aborted on purpose (the page moved on): no retry. A network failure is retried, then rethrown.
        if (request.signal?.aborted || (error instanceof DOMException && error.name === "AbortError"))
          throw error;
        if (last) throw error;
      }
      await sleep(wait, request.signal);
    }
  };
}
