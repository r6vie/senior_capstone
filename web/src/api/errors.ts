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

/** How long a 429 asks us to wait, from its Retry-After, in milliseconds (at most two minutes); null if it says
 *  nothing usable. */
export function retryAfterMs(response: Response | undefined): number | null {
  const seconds = Number(response?.headers.get("Retry-After"));
  if (!Number.isFinite(seconds) || seconds <= 0) return null;
  return Math.min(seconds, 120) * 1000;
}
