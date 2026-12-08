/** For a call that never got an answer (the connection dropped): read like an API error, so one path shows it. */
export const NO_CONNECTION = { detail: "We couldn't reach Trove. Check your connection and try again." };

// Turn a FastAPI error body ({"detail": ...}) into one sentence a member can read.
export function errorMessage(error: unknown): string {
  if (!error || typeof error !== "object" || !("detail" in error)) {
    return "Something went wrong. Please try again.";
  }
  const { detail } = error as { detail: unknown };
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((issue: { loc?: unknown[]; msg?: string }) => {
        const field = issue.loc?.at(-1);
        // Pydantic starts the message of our own validators with "Value error, ": a member shouldn't see that.
        const message = (issue.msg ?? "Invalid value.").replace(/^Value error, /, "");
        return `${typeof field === "string" ? `${field}: ` : ""}${message}`;
      })
      .join(" ");
  }
  return "Something went wrong. Please try again.";
}

/** Too many requests (429): said as what it is, never as a sign-in problem (QC 2026-12-06). */
export const BUSY_LINE = "The library is busy. Try again in a minute.";

/** How long a 429 asks us to wait, from its Retry-After, in milliseconds (at most `cap` seconds, two minutes by
 *  default); null if it says nothing usable. */
export function retryAfterMs(response: Response | undefined, cap = 120): number | null {
  const seconds = Number(response?.headers.get("Retry-After"));
  if (!Number.isFinite(seconds) || seconds <= 0) return null;
  return Math.min(seconds, cap) * 1000;
}

/** The API's one word for "the Librarian (the AI) is unavailable": a 503 with this code (ai-away contract). */
export const AI_UNAVAILABLE = "ai_unavailable";

/** Whether an error body says the Librarian is away. Its `detail` is a fallback the page never shows. */
export function isAway(error: unknown): boolean {
  return Boolean(error && typeof error === "object" && "code" in error && error.code === AI_UNAVAILABLE);
}

/** The last four characters of the response's request id, for "Ref. 7Q2X" on the broke page; null without one. */
export function requestRef(response: Response | undefined): string | null {
  const id = response?.headers.get("X-Request-Id");
  return id ? id.slice(-4) : null;
}

/** Which error page a failed page load shows (docs/design/system.md, "when something goes wrong"). 404 and 403 look
 *  the same, so nobody learns that a page they can't open exists. */
export type PageErrorKind = "lost" | "broke" | "offline" | "away";

export function pageErrorKind(error: unknown, response: Response | undefined): PageErrorKind {
  if (!response) return "offline";
  if (response.status === 404 || response.status === 403) return "lost";
  if (response.status === 503 && isAway(error)) return "away";
  return "broke";
}
