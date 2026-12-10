import { api } from "../../api/client";
import type { components } from "../../api/schema";

// A book is fetched as soon as a reader shows interest in it (pointing at it on the shelf, or focusing it), so when
// it opens, its contents are already there: nothing on its pages appears or changes while it comes forward.
// Answers are kept briefly; an older one is fetched again.

type PublicBook = components["schemas"]["PublicBookResponse"];
type BookAnswer = Awaited<ReturnType<typeof fetchBook>>;

const FRESH_MS = 60_000;
const books = new Map<string, { at: number; answer: Promise<BookAnswer> }>();
const ready = new Map<string, PublicBook>();
/** `title` and `authorName` are there when the member has a book (the shelf's block shows them). */
type Own = { id: string | null; design?: string | null; title?: string; authorName?: string };
let own: { at: number; answer: Promise<Own | null> } | null = null;
let ownReady: Own | null = null;

function fetchBook(id: string) {
  return api.GET("/books/{book_id}", { params: { path: { book_id: id } } });
}

/** The book's answer, from an earlier preload when it is recent, else fetched now. `again` always fetches. */
export function loadBook(id: string, again = false): Promise<BookAnswer> {
  const kept = books.get(id);
  if (kept && !again && Date.now() - kept.at < FRESH_MS) return kept.answer;
  const answer = fetchBook(id).then((result) => {
    if (result.data) ready.set(id, result.data);
    else books.delete(id);
    return result;
  });
  answer.catch(() => books.delete(id));
  books.set(id, { at: Date.now(), answer });
  return answer;
}

/** The book if a recent preload already brought it, so a reader can open with it in hand. */
export function loadedBook(id: string): PublicBook | null {
  const kept = books.get(id);
  return kept && Date.now() - kept.at < FRESH_MS ? (ready.get(id) ?? null) : null;
}

/** Which book is the member's own (null id: none yet), to tell Ask to check out from My book. `within`: reuse an
 *  answer only if it was asked for this recently (for what shows the book's title, which its author may have just
 *  changed). */
export function loadOwnBook(within = FRESH_MS): Promise<Own | null> {
  if (own && Date.now() - own.at < within) return own.answer;
  const answer = api
    .GET("/books/me")
    .then(({ data, response }) => {
      // null is the API saying "no book yet", and a visitor (401) has none either; only a failed call is unknown.
      const known =
        data !== undefined || response.status === 401
          ? data
            ? { id: data.id, design: data.design ?? null, title: data.title, authorName: data.author_name }
            : { id: null, design: null }
          : null;
      if (known) ownReady = known;
      else own = null;
      return known;
    })
    .catch(() => {
      own = null;
      return null;
    });
  own = { at: Date.now(), answer };
  return answer;
}

let ownChanges = 0;

/** Counts the times the member's own book was forgotten (it changed): what was drawn of it before is out of date. */
export function ownBookChanges(): number {
  return ownChanges;
}

export function loadedOwnBook(): Own | null {
  return own && Date.now() - own.at < FRESH_MS ? ownReady : null;
}

/** Whose own book the answer kept here is (undefined: no one has said). */
let ownMember: string | null | undefined;

/** Who is signed in (null: a visitor). Another member than the answer kept here was asked for, so it is forgotten;
 *  the same one keeps it, even across the shell mounting again (from the interview, which read it on the way out). */
export function ownBookFor(member: string | null): void {
  if (member !== ownMember) forgetOwnBook();
  ownMember = member;
}

/** The member's own book changed (its design), so the next look fetches it again. */
export function forgetOwnBook(): void {
  own = null;
  ownReady = null;
  ownChanges += 1;
}

/** Forgets everything fetched, so each test starts from nothing. */
export function forgetLoadedBooks(): void {
  books.clear();
  ready.clear();
  own = null;
  ownReady = null;
}
