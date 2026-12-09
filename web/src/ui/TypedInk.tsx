import type { ReactNode } from "react";

/** The typed part of a line that types itself in, followed by the rest of the line, there but unseen. The rest keeps
 *  every word on the line it will end on, so a word that won't fit starts on the next line instead of starting at
 *  the end of this one and jumping down as it grows (Josef, 2026-12-08). Goes inside the aria-hidden, typed layer. */
export function TypedInk({ text, count, caret }: { text: string; count: number; caret?: ReactNode }) {
  return (
    <>
      {text.slice(0, count)}
      {count < text.length && caret}
      <span className="typed-rest">{text.slice(count)}</span>
    </>
  );
}
