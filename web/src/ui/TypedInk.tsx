import { useLayoutEffect, useRef } from "react";

/** A line typing itself in: the whole line in one run of text, laid out exactly as it ends, with the letters past
 *  `count` only painted out. Splitting it into the typed part and an unseen rest gave the line a different place to
 *  break while it typed, so a word could start on one line and then jump to the next (Josef, 2026-12-08 and
 *  2026-12-10). Where the browser can't paint letters out, the line is simply whole. */
export function TypedInk({ text, count }: { text: string; count: number }) {
  const line = useRef<HTMLSpanElement>(null);
  useLayoutEffect(() => {
    const words = line.current?.firstChild;
    const unseen = untyped();
    if (!words || !unseen || count >= text.length) return;
    const rest = document.createRange();
    rest.setStart(words, Math.max(0, count));
    rest.setEnd(words, text.length);
    unseen.add(rest);
    return () => {
      unseen.delete(rest);
    };
  }, [count, text]);
  return <span ref={line}>{text}</span>;
}

let unseenLetters: Highlight | null = null;
/** The letters not yet typed, everywhere a line types in: painted out by `::highlight(typing-rest)` (styles.css). Null
 *  where the browser has no highlights. */
export function untyped(): Highlight | null {
  if (unseenLetters) return unseenLetters;
  if (typeof Highlight === "undefined" || typeof CSS === "undefined" || !CSS.highlights) return null;
  unseenLetters = new Highlight();
  CSS.highlights.set("typing-rest", unseenLetters);
  return unseenLetters;
}
