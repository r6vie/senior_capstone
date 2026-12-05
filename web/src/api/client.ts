import createClient from "openapi-fetch";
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

export const api = createClient<paths>({ baseUrl: "/api", credentials: "same-origin" });

/** Sent when the server no longer knows this browser's session (it ran out, was ended elsewhere, or the server
 *  moved database): AuthProvider then signs the member out where they are, keeping their drafts. */
export const SESSION_ENDED = "trove:session-ended";

api.use({
  onRequest({ request }) {
    request.headers.set(CSRF_HEADER, "1");
    return request;
  },
  onResponse({ request, response }) {
    // Only a call made while signed in can find the session ended; signing in or out answers 401 for other
    // reasons.
    const path = new URL(request.url, window.location.origin).pathname;
    if (response.status === 401 && session.get() && !/\/auth\/(login|logout)$/.test(path)) {
      session.clear();
      window.dispatchEvent(new Event(SESSION_ENDED));
    }
    return response;
  },
});
