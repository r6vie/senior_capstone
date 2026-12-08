import { useLayoutEffect, useRef } from "react";
import { Floor } from "../../ui/Floor";
import { type ExpressionName, LibrarianRig } from "../../ui/rig";
import { IvTop } from "./InterviewFrame";
import { LeftoverWords, useLeftovers, useSavedLine } from "./LeftoverWords";
import { reducedMotion } from "./librarian/pen";
import "./EndOfInterview.css";

// The interview's end (InterviewEnd, approved by Josef 2026-12-07). The question and the box have sunk away; the
// spectacles glide from the head of the question to the centre and grow, and "That's enough for a book." fades up
// under them while they write. The wait is only for the three titles. When they come, the reveal takes over in the
// same place (BookReveal's arrival): the line goes, the spectacles watch, and the book rises in front of them.

export const END_LINE = "That’s enough for a book.";
/** The glide to the centre, after the 400 ms sink. */
const GLIDE_MS = 600;
/** However quickly the titles come, the wait is held this long, so it reads as a moment rather than a flicker. */
export const END_HOLD_MS = 1200;

/** Where the small spectacles were at the head of the question, set as the question sinks away. */
let glideFrom: DOMRect | null = null;
export function markGlideFrom() {
  glideFrom = document.querySelector(".iv-qmark")?.getBoundingClientRect() ?? null;
}

/** The centred spectacles and the line: shared by the wait and the start of the reveal, so the handover is seamless. */
export function EndSpectacles({
  expression,
  line,
}: {
  expression: ExpressionName;
  line: "in" | "out" | null;
}) {
  const mark = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const from = glideFrom;
    glideFrom = null;
    const element = mark.current;
    if (!from || !element || reducedMotion()) return;
    // From the small mark's place and size to the centre, in one ease-out.
    const to = element.getBoundingClientRect();
    element.style.transform = `translate(${from.left - to.left}px, ${from.top - to.top}px) scale(${from.width / to.width})`;
    element.getBoundingClientRect();
    element.style.transition = `transform ${GLIDE_MS}ms cubic-bezier(0.2, 0.7, 0.2, 1)`;
    element.style.transform = "";
  }, []);
  return (
    <div className="end-centre" aria-hidden={line === null || line === "out" || undefined}>
      <div ref={mark} className="end-mark">
        <LibrarianRig expression={expression} />
      </div>
      {line && (
        <p className="end-line" data-out={line === "out" || undefined}>
          {END_LINE}
        </p>
      )}
    </div>
  );
}

export function EndOfInterview() {
  // Words that couldn't be saved stay on screen, usable, through the wait; and the wait says only the rest is saved.
  const { items } = useLeftovers();
  const saved = useSavedLine();
  return (
    <div className="interview end-wait">
      <IvTop links="off" />
      <Floor />
      <LeftoverWords />
      <main className="end-act" aria-busy="true">
        <EndSpectacles expression="write" line="in" />
        {items.length > 0 && <p className="iv-note end-saved">{saved}</p>}
      </main>
    </div>
  );
}
