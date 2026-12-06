// Where a visitor goes once they have joined (open browsing, docs/design/system.md Additions, approved by Josef
// 2026-12-06). It is kept in this tab's storage, not the address, because joining passes through the code step and
// may be reloaded on the way.
//   - "checkout": they asked to check out a book; they land on that book's request.
//   - "search": they focused search while signed out; they land back in search, with the field focused.
// With neither, joining goes straight into the interview, with "Finish later" in its bar.

export type JoinReturn = { kind: "checkout"; bookId: string } | { kind: "search" };

const RETURN_KEY = "trove_join_return";
const FINISH_LATER_KEY = "trove_finish_later";

function read(key: string): string | null {
  try {
    return sessionStorage.getItem(key);
  } catch {
    return null;
  }
}

function write(key: string, value: string | null): void {
  try {
    if (value === null) sessionStorage.removeItem(key);
    else sessionStorage.setItem(key, value);
  } catch {
    // Storage blocked: joining still works, and lands on the shelf.
  }
}

export function setJoinReturn(next: JoinReturn | null): void {
  write(RETURN_KEY, next ? JSON.stringify(next) : null);
}

export function joinReturn(): JoinReturn | null {
  const kept = read(RETURN_KEY);
  if (!kept) return null;
  try {
    const value = JSON.parse(kept) as JoinReturn;
    if (value.kind === "checkout" && typeof value.bookId === "string") return value;
    if (value.kind === "search") return value;
  } catch {
    // Unreadable: as if there were none.
  }
  return null;
}

/** The place to land once signed in, and the state to land with; the kept return is used up. */
export function takeJoinReturn(): { to: string; state?: { openSearch: true } } | null {
  const next = joinReturn();
  setJoinReturn(null);
  if (!next) return null;
  if (next.kind === "checkout") return { to: `/checkouts/new/${encodeURIComponent(next.bookId)}` };
  return { to: "/", state: { openSearch: true } };
}

/** Joined from the front page or "Create your own book": the interview offers "Finish later" instead of "Leave". */
export function markFinishLater(on: boolean): void {
  write(FINISH_LATER_KEY, on ? "1" : null);
}

export function finishingLater(): boolean {
  return read(FINISH_LATER_KEY) === "1";
}
