// The words a member searched before opening a book, kept per book for this tab, so a checkout started from a search
// can hand them to "Help me write it" as its seed (open browsing API, `seed`). The card itself still starts empty.

const KEY = "trove_search_seed";
const MAX_SEED = 300;

function all(): Record<string, string> {
  try {
    return JSON.parse(sessionStorage.getItem(KEY) ?? "{}") as Record<string, string>;
  } catch {
    return {};
  }
}

export function rememberSearchSeed(bookId: string, words: string): void {
  if (!words) return;
  try {
    sessionStorage.setItem(KEY, JSON.stringify({ ...all(), [bookId]: words.slice(0, MAX_SEED) }));
  } catch {
    // Storage blocked: the draft is written from the answer alone.
  }
}

export function searchSeed(bookId: string): string | undefined {
  return all()[bookId] || undefined;
}

/** Opened from the shelf rather than a search: a checkout of it has no search behind it. */
export function forgetSearchSeed(bookId: string): void {
  const kept = all();
  if (!(bookId in kept)) return;
  delete kept[bookId];
  try {
    sessionStorage.setItem(KEY, JSON.stringify(kept));
  } catch {
    // Storage blocked: nothing was kept.
  }
}
