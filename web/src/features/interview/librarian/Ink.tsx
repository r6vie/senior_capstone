import type { CSSProperties } from "react";
import { useRef } from "react";
import type { Rect } from "./AnswerText";
import { Hand, rubTime } from "./Hand";
import { seeded } from "./pen";
import { loopOf, strokeOf } from "./shapes";
import { NOTE_AFTER_S, noteOf, type ShownMark } from "./useLibrarian";

/** A note's line eases open over this long (.lib-at in Librarian.css): the space comes first, then the ink. */
const LINE_OPENS_S = 0.24;

// The Librarian's marks, drawn over the answer on their own layer: strokes from left to right, the note
// at pen pace after them, and rubbed out from the left, line first and then the note. A mark whose
// words were deleted is rubbed out where they last were.

const STROKED = new Set(["underline", "strike", "highlight", "question"]);
/** A question's dots: 3px across on a 6px pitch, the row ending on the last whole dot that fits. */
const DOT = 3;
const DOT_PITCH = 6;

// Each mark's own hand-drawn stroke, seeded from its id: never the same line twice, never a ruler.
const SHAPE: Record<string, "under" | "strike"> = {
  underline: "under",
  strike: "strike",
};

function wobble(id: string) {
  const random = seeded(id);
  return { stroke: (random() - 0.5) * 3, note: -1 - random() * 3, nudge: Math.round(random() * 6) };
}

export function Ink({ marks, rects }: { marks: ShownMark[]; rects: Map<string, Rect[]> }) {
  // Where each mark last was, so a mark can still be rubbed out after its words are gone.
  const last = useRef(new Map<string, Rect[]>());
  // A note near the right edge is written a little further left, so it stays on the page. The layer's
  // width is read as it renders, which is after the field was measured.
  const layer = useRef<HTMLDivElement>(null);
  const room = layer.current?.clientWidth ?? Number.POSITIVE_INFINITY;
  const onPage = (left: number, note: string) => Math.max(2, Math.min(left, room - note.length * 9.6 - 6));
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
        const kind = SHAPE[mark.move];
        const note = noteOf(mark);
        const style = {
          "--r": `${shape.stroke.toFixed(2)}deg`,
          "--rub": `${rubTime(mark.anchor)}s`,
          ...(kind ? { "--shape": strokeOf(kind, mark.id) } : {}),
        } as CSSProperties;
        const strokes =
          mark.move === "highlight" || mark.move === "underline" || mark.move === "question"
            ? lines
            : mark.move === "strike"
              ? [first]
              : [];
        return (
          <div key={mark.id} className="lib-mark" data-move={mark.move} data-life={life} style={style}>
            {STROKED.has(mark.move) &&
              strokes.map((line, index) => (
                <span
                  // biome-ignore lint/suspicious/noArrayIndexKey: one stroke per line of the phrase
                  key={index}
                  className="lib-stroke"
                  style={{
                    left: line.left,
                    top: line.top,
                    width: line.width,
                    height: line.height,
                  }}
                >
                  <i
                    style={
                      mark.move === "question"
                        ? { width: Math.max(0, Math.floor((line.width - DOT) / DOT_PITCH)) * DOT_PITCH + DOT }
                        : undefined
                    }
                  />
                </span>
              ))}
            {mark.move === "circle" &&
              lines.map((line, index) => (
                <svg
                  // biome-ignore lint/suspicious/noArrayIndexKey: one loop per line of the phrase
                  key={index}
                  className="lib-loop"
                  style={{ left: line.left - 12, top: line.top - 12 }}
                  width={line.width + 24}
                  height={line.height + 24}
                  viewBox={`-12 -12 ${line.width + 24} ${line.height + 24}`}
                  aria-hidden="true"
                >
                  <path d={loopOf(line.width, line.height, `${mark.id}:${index}`)} pathLength={1} />
                </svg>
              ))}
            {note && (
              <span
                className="lib-note"
                style={
                  {
                    left: onPage(first.left + shape.nudge - 2, note),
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
