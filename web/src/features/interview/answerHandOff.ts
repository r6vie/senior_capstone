// An answer sent from My book goes on to the interview at once, and the interview shows its usual wait while the
// answer (and the Librarian's following question) is written. A promise can't ride in the router's state, so it
// waits here for the interview page to pick it up.

export type HandedAnswer = { words: string; sent: Promise<"saved" | "stale"> };

let handed: HandedAnswer | null = null;

export function handOverAnswer(words: string, sent: Promise<"saved" | "stale">) {
  // A failure is read by the interview page; until then it mustn't count as unhandled.
  sent.catch(() => undefined);
  handed = { words, sent };
}

/** The answer on its way, if any. Left in place until it is done with, so a remount (StrictMode) still finds it. */
export function handedAnswer(): HandedAnswer | null {
  return handed;
}

export function doneWithHandedAnswer(answer: HandedAnswer) {
  if (handed === answer) handed = null;
}
