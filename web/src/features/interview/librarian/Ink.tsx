import type { CSSProperties } from "react";
import { useRef } from "react";
import type { Rect } from "./AnswerText";
import { Hand, rubTime } from "./Hand";
import { seeded } from "./pen";
import { drawnMove, loopOf, strokeOf } from "./shapes";
import { NOTE_AFTER_S, noteOf, type ShownMark } from "./useLibrarian";

/** A note's line eases open over this long (.lib-at in Librarian.css): the space comes first, then the ink. */
const LINE_OPENS_S = 0.24;

// The Librarian's marks, drawn over the answer on their own layer: strokes from left to right, the note
// at pen pace after them, and rubbed out from the left, line first and then the note. A mark whose
// words were deleted is rubbed out where they last were.

const STROKED = new Set(["underline", "strike", "highlight", "question"]);
/** Clear space between two notes written over the same line. */
const NOTE_GAP = 14;

// Each mark's own hand-drawn stroke, seeded from its id: never the same line twice, never a ruler.
const SHAPE: Record<string, "under" | "strike"> = {
  underline: "under",
  // A question is underlined as any underline is, its question written above (Josef, 2026-12-08).
  question: "under",
  strike: "strike",
};

/** How far a stroke's right end may drift from its left, in px: a little up, a little more down. A stroke turned by a
 *  fixed angle climbed into the words on a long line (12px over 600px; Josef, 2026-12-10), so the drift is in px and
 *  the angle follows from each line's width. Up is kept smaller: the band under the words ends at their baseline. */
const DRIFT_UP = 0.6;
const DRIFT_DOWN = 1.6;

function wobble(id: string) {
  const random = seeded(id);
  const drift = random() * 2 - 1;
  return {
    drift: drift < 0 ? drift * DRIFT_UP : drift * DRIFT_DOWN,
    // A note leans up a little, about its middle (Librarian.css), so neither end comes near the line above.
    note: -0.8 - random() * 1.4,
    nudge: Math.round(random() * 6),
  };
}

/** A stroke's turn for a line `width` wide: its drift, as an angle, so the right end moves the same px on any line. */
function turnOf(drift: number, width: number): string {
  return `${((Math.atan2(drift, Math.max(width, 1)) * 180) / Math.PI).toFixed(3)}deg`;
}

/** Below this, a phrase's piece of a line is the space it wrapped at, not words: no stroke there. */
const SLIVER = 6;

/** About how wide a note is written: Caveat runs some 0.42em a letter. */
function noteWidth(note: string, size: number): number {
  return note.length * size * 0.42 + 6;
}

export function Ink({ marks, rects }: { marks: ShownMark[]; rects: Map<string, Rect[]> }) {
  // Where each mark last was, so a mark can still be rubbed out after its words are gone.
  const last = useRef(new Map<string, Rect[]>());
  // A note near the right edge is written a little further left, so it stays on the page. The layer's
  // width is read as it renders, which is after the field was measured.
  const layer = useRef<HTMLDivElement>(null);
  const room = layer.current?.clientWidth ?? Number.POSITIVE_INFINITY;
  const size = typeof window !== "undefined" && window.matchMedia?.("(max-width: 719px)").matches ? 21 : 23;
  // Notes never overlap (Josef, 2026-12-08). Over one line, each in reading order goes where its words are, moved right
  // past the note before it, or left to stay on the page; one that still can't fit waits, unwritten, until there is
  // room (its mark is drawn meanwhile).
  const notes = new Map<string, number | null>();
  const taken = new Map<number, [number, number][]>();
  const order = marks
    .map(({ mark }) => ({
      mark,
      lines: rects.get(mark.id)?.length ? rects.get(mark.id) : last.current.get(mark.id),
    }))
    .filter(({ mark, lines }) => noteOf(mark) && lines?.[0])
    .sort(
      (a, b) =>
        (a.lines?.[0]?.top ?? 0) - (b.lines?.[0]?.top ?? 0) ||
        (a.lines?.[0]?.left ?? 0) - (b.lines?.[0]?.left ?? 0),
    );
  for (const { mark, lines } of order) {
    const first = lines?.[0] as Rect;
    const width = noteWidth(noteOf(mark) as string, size);
    const row = Math.round(first.top);
    const spans = taken.get(row) ?? [];
    let left = Math.max(2, first.left + wobble(mark.id).nudge - 2);
    for (const [from, to] of spans)
      if (left < to + NOTE_GAP && left + width > from - NOTE_GAP) left = to + NOTE_GAP;
    left = Math.min(left, room - width);
    const clear =
      left >= 2 && spans.every(([from, to]) => left + width + NOTE_GAP <= from || left >= to + NOTE_GAP);
    notes.set(mark.id, clear ? left : null);
    if (clear) taken.set(row, [...spans, [left, left + width]]);
  }
  for (const [id, lines] of rects) if (lines.length) last.current.set(id, lines);
  for (const id of last.current.keys())
    if (!marks.some((shown) => shown.mark.id === id)) last.current.delete(id);

  return (
    <div className="lib-ink" aria-hidden="true" ref={layer}>
      {marks.map(({ mark, life }) => {
        const lines = rects.get(mark.id)?.length ? (rects.get(mark.id) as Rect[]) : last.current.get(mark.id);
        // Nothing to draw until the field has been laid out; the mark is still there.
        const first = lines?.[0];
        if (!lines || !first)
          return <div key={mark.id} className="lib-mark" data-move={mark.move} data-life={life} />;
        const shape = wobble(mark.id);
        const move = drawnMove(mark.move, mark.anchor, lines.length);
        const kind = SHAPE[move];
        const noteLeft = notes.get(mark.id);
        const note = noteLeft === null || noteLeft === undefined ? null : noteOf(mark);
        const style = {
          "--rub": `${rubTime(mark.anchor)}s`,
          ...(kind ? { "--shape": strokeOf(kind, mark.id) } : {}),
        } as CSSProperties;
        // One stroke a line; a wrapped phrase's trailing space at a line's end is left out.
        const strokes =
          move === "highlight" || move === "underline" || move === "question"
            ? lines.filter((line) => lines.length === 1 || line.width >= SLIVER)
            : move === "strike"
              ? [first]
              : [];
        return (
          <div key={mark.id} className="lib-mark" data-move={move} data-life={life} style={style}>
            {STROKED.has(move) &&
              strokes.map((line, index) => (
                <span
                  // biome-ignore lint/suspicious/noArrayIndexKey: one stroke per line of the phrase
                  key={index}
                  className="lib-stroke"
                  style={
                    {
                      left: line.left,
                      top: line.top,
                      width: line.width,
                      height: line.height,
                      "--r": turnOf(shape.drift, line.width),
                    } as CSSProperties
                  }
                >
                  <i />
                </span>
              ))}
            {move === "circle" && (
              <svg
                className="lib-loop"
                style={{ left: first.left - 12, top: first.top - 12 }}
                width={first.width + 24}
                height={first.height + 24}
                viewBox={`-12 -12 ${first.width + 24} ${first.height + 24}`}
                aria-hidden="true"
              >
                <path d={loopOf(first.width, first.height, `${mark.id}:0`)} pathLength={1} />
              </svg>
            )}
            {note && (
              <span
                className="lib-note"
                style={
                  {
                    left: noteLeft,
                    top: first.top,
                    "--rot": `${shape.note.toFixed(2)}deg`,
                  } as CSSProperties
                }
              >
                <Hand
                  text={note}
                  life={life}
                  delay={LINE_OPENS_S + (mark.move === "note" ? 0 : NOTE_AFTER_S)}
                />
              </span>
            )}
          </div>
        );
      })}
    </div>
  );
}
