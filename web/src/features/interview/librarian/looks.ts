// When the Librarian looks at an answer (Josef, 2026-12-08). The server runs the same rules in
// librarian.nothing_to_read, so a look the client sends early is simply skipped there.
//
// A look needs a trigger: a sentence has ended (. ? ! or a line break) since the last look, or the member has
// paused. It needs enough new content: about four words, or 25 characters of them, not seen at the last look,
// so "hello. hello. hello." is read once and text pasted again adds nothing. And looks start at least five
// seconds apart, one at a time; a trigger that comes too early waits for its turn rather than being dropped.

export const PAUSE_MS = 5000;
export const LOOK_GAP_MS = 5000;
export const NEW_WORDS = 4;
export const NEW_CHARS = 25;

const WORD = /[\p{L}\p{N}][\p{L}\p{N}'’-]*/gu;

function wordsOf(text: string): string[] {
  return (text.toLocaleLowerCase().replace(/’/g, "'").match(WORD) ?? []).map((w) => w.replace(/['-]+$/, ""));
}

/** Words in `text` not among those read at the last look, and how many characters they hold. */
export function newContent(seen: string, text: string): { words: number; chars: number } {
  const known = new Set(wordsOf(seen));
  const fresh = new Set(wordsOf(text).filter((w) => !known.has(w)));
  let chars = 0;
  for (const w of fresh) chars += w.length;
  return { words: fresh.size, chars };
}

function endings(text: string): number {
  return (text.match(/[.!?](?=\s|$)|\n/g) ?? []).length;
}

/** Whether a sentence has ended (or a line broken) since `before`. */
export function sentenceEnded(before: string, text: string): boolean {
  return endings(text) > endings(before) || (/[.!?]\s*$/.test(text) && !/[.!?]\s*$/.test(before));
}

/** Whether the text has a reason to be read: a trigger, and enough that's new since the last look. */
export function worthALook(seen: string, text: string, paused: boolean): boolean {
  if (!text.trim() || text.trim() === seen.trim()) return false;
  const { words, chars } = newContent(seen, text);
  return (paused || sentenceEnded(seen, text)) && (words >= NEW_WORDS || chars >= NEW_CHARS);
}

/** How long a look that's ready now has to wait for the five-second gap after the last one began. */
export function waitFor(lastStarted: number, now: number): number {
  return Math.max(0, lastStarted + LOOK_GAP_MS - now);
}

// Dictation (Josef, 2026-12-08): a dictated word counts toward a look once it has stood in the transcript for
// about three seconds, final or not, which gives the recognizer time to clean it up. A slip that still gets
// through is read like a typo, and a mark on a word that changes later drops quietly.
export const STEADY_MS = 3000;

/** Each word of the live transcript, and when it last changed. */
export interface Heard {
  words: string[];
  since: number[];
}

/** The transcript as it stands now, keeping the time of every word that hasn't changed. */
export function hear(before: Heard, transcript: string, now: number): Heard {
  const words = transcript.split(/\s+/).filter(Boolean);
  const since = words.map((word, i) => (before.words[i] === word ? (before.since[i] ?? now) : now));
  return { words, since };
}

/** The words that have stood for STEADY_MS, up to the first that hasn't: what the Librarian may read. */
export function steady(heard: Heard, now: number): string {
  const kept: string[] = [];
  for (const [i, word] of heard.words.entries()) {
    if (now - (heard.since[i] ?? now) < STEADY_MS) break;
    kept.push(word);
  }
  return kept.join(" ");
}

/** What the Librarian reads while the member dictates: what was typed before, then the steady words. */
export function dictatedAnswer(typed: string, heard: Heard, now: number): string {
  return [typed.trimEnd(), steady(heard, now)].filter(Boolean).join(" ");
}
