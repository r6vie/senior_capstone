import createClient from "openapi-fetch";
import { forgetPages } from "./remember";
import { withQuietRetries } from "./retry";
import type { paths } from "./schema";

// schema.ts is generated from the backend (scripts/generate_api_client.py). Never edit it by hand.
// Every call is typed from the backend's models: if the API changes, TypeScript shows what broke.

// The session itself is an HttpOnly cookie the browser sends on its own, out of reach of scripts. This only
// remembers whether this page has seen the member signed in, so a 401 can tell "the session ended" from
// "nobody signed in".
let signedIn = false;
export const session = {
  get: () => signedIn,
  set: () => {
    signedIn = true;
  },
  clear: () => {
    signedIn = false;
  },
};

// Sessions lived in sessionStorage until 2026-12; a token left there is no longer used.
try {
  sessionStorage.removeItem("trove_session");
} catch {
  // Storage can be blocked; there's nothing to clean up then.
}

// The API refuses a cookie-signed request that changes something without this header, which a page on
// another site can't add (trove/auth/service.py, CSRF_HEADER).
const CSRF_HEADER = "X-Trove-CSRF";

// index.html starts the first screen's reads while this code is still downloading (window.__troveEarly, keyed by path
// and query). The first identical GET takes that answer instead of asking again, if it was started moments ago; every
// later call asks the server as usual.
const EARLY_MS = 10_000;
type Early = Record<string, { at: number; response: Promise<Response> } | undefined>;

function fetchOrEarly(request: Request): Promise<Response> {
  const early = (window as { __troveEarly?: Early }).__troveEarly;
  if (early && request.method === "GET") {
    const url = new URL(request.url, window.location.origin);
    const key = url.pathname + url.search;
    const kept = early[key];
    if (kept) {
      delete early[key];
      if (performance.now() - kept.at < EARLY_MS) return kept.response;
    }
  }
  return fetch(request);
}

export const api = createClient<paths>({
  baseUrl: "/api",
  credentials: "same-origin",
  fetch: withQuietRetries(fetchOrEarly),
});

/** Sent when the server no longer knows this browser's session (it ran out, was ended elsewhere, or the server
 *  moved database): AuthProvider then signs the member out where they are, keeping their drafts. */
export const SESSION_ENDED = "trove:session-ended";

api.use({
  onRequest({ request }) {
    request.headers.set(CSRF_HEADER, "1");
    if (request.method !== "GET") forgetPages();
    return request;
  },
  onResponse({ request, response }) {
    // Only a call made while signed in can find the session ended; signing in or out answers 401 for other
    // reasons.
    const path = new URL(request.url, window.location.origin).pathname;
    // Again once the change has landed, for a read that was asked for while it was being saved.
    if (request.method !== "GET") forgetPages();
    if (response.status === 401 && session.get() && !/\/auth\/(login|logout)$/.test(path)) {
      session.clear();
      window.dispatchEvent(new Event(SESSION_ENDED));
    }
    return response;
  },
});
