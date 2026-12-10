import { type CSSProperties, memo, useEffect, useMemo, useState } from "react";
import { type Cell, dot, type Grid } from "./shade";

// Shadow 3 drawn: one SVG per backdrop, in the backdrop's own coordinates, holding a group of whole cells per book (or
// per empty place). Each cell's paper overlaps its neighbours by half a pixel, so no hairline seams show between
// cells. A book that moves hides its group while it travels, and it fades back in on landing (120ms).

export type ToneGroup = {
  key: string;
  cells: Cell[];
  hidden?: boolean;
  /** Its shade when the book above it has risen (a hover): drawn on the same cells, so the dots only resize. */
  risenCells?: Cell[];
  risen?: boolean;
};

export function Tone({
  grid,
  groups,
  className,
  style,
}: {
  grid: Grid;
  groups: ToneGroup[];
  className?: string;
  style?: CSSProperties;
}) {
  return (
    <svg
      className={className ? `tone ${className}` : "tone"}
      style={style}
      aria-hidden="true"
      focusable="false"
    >
      {groups.map((group) => (
        <ToneCells key={group.key} grid={grid} group={group} />
      ))}
    </svg>
  );
}

/** How long a shade that has settled back keeps its live dots: past the longest way down (210ms), with room. */
const SETTLED_MS = 400;

/** One group's cells. Memoised: a hover changes one group, so only its dots are drawn again, not every book's.
 *  At rest a group is drawn as one path for its cells' paper and one per dot colour, about 70 elements rather
 *  than a thousand: a shelf has some 30 groups, and every element is restyled whenever the page is (the book
 *  screen making the page inert took 80ms over 34,000 of them; Josef, 2026-12-08: "it waits before it opens").
 *  Only a shade that is rising, or has just settled back, has a circle per dot to ease. */
const ToneCells = memo(function ToneCells({ grid, group }: { grid: Grid; group: ToneGroup }) {
  const risen = Boolean(group.risen);
  const [live, setLive] = useState(risen);
  if (risen && !live) setLive(true);
  useEffect(() => {
    if (risen || !live) return;
    const timer = setTimeout(() => setLive(false), SETTLED_MS);
    return () => clearTimeout(timer);
  }, [risen, live]);
  const drawn = useMemo(() => restingPaths(grid, group.cells), [grid, group.cells]);
  return (
    <g className="tone-group" data-hidden={group.hidden || undefined}>
      <path fill={grid.paper} d={drawn.paper} />
      {group.risenCells && live ? (
        <RisingDots grid={grid} group={group} />
      ) : (
        drawn.dots.map(([fill, d]) => <path key={fill} fill={fill} d={d} />)
      )}
    </g>
  );
});

/** A group at rest: its cells' paper squares (each overlapping its neighbours by half a pixel, so no hairline seams
 *  show) as one path, and its dots as one path per colour, each dot a closed circle. */
function restingPaths(grid: Grid, cells: Cell[]): { paper: string; dots: [string, string][] } {
  const s = grid.step;
  const side = s + 1;
  let paper = "";
  const byFill = new Map<string, string>();
  for (const cell of cells) {
    paper += `M${cell.cx - s / 2 - 0.5} ${cell.cy - s / 2 - 0.5}h${side}v${side}h${-side}z`;
    const r = Number(cell.r.toFixed(2));
    const circle = `M${cell.cx - r} ${cell.cy}a${r} ${r} 0 1 0 ${2 * r} 0a${r} ${r} 0 1 0 ${-2 * r} 0z`;
    byFill.set(cell.fill, (byFill.get(cell.fill) ?? "") + circle);
  }
  return { paper, dots: [...byFill] };
}

/** A shade that rises with its book: every cell of either state, each dot easing between its two sizes and colours
 *  in place (--rise, ui/styles.css), so the dots never move. A cell missing from one state is the backdrop's own dot
 *  there. Its dots are drawn at rest first and rise a frame later, so a shade that has just become live still eases
 *  up rather than appearing risen. */
function RisingDots({ grid, group }: { grid: Grid; group: ToneGroup }) {
  const [armed, setArmed] = useState(false);
  useEffect(() => {
    const frame = requestAnimationFrame(() => setArmed(true));
    return () => cancelAnimationFrame(frame);
  }, []);
  const at = (cells: Cell[]) => new Map(cells.map((cell) => [`${cell.cx},${cell.cy}`, cell]));
  const rest = at(group.cells);
  const risen = at(group.risenCells ?? []);
  const keys = [...new Set([...rest.keys(), ...risen.keys()])];
  return (
    <g data-rising="" data-risen={(armed && group.risen) || undefined}>
      {keys.map((key) => {
        const [cx, cy] = key.split(",").map(Number) as [number, number];
        const plain = { cx, cy, ...dot(grid, 0, cy) };
        const a = rest.get(key) ?? plain;
        const b = risen.get(key) ?? plain;
        const style = {
          "--r0": `${a.r.toFixed(2)}px`,
          "--r1": `${b.r.toFixed(2)}px`,
          "--f0": a.fill,
          "--f1": b.fill,
        } as CSSProperties;
        return <circle key={key} cx={cx} cy={cy} style={style} />;
      })}
    </g>
  );
}

/** The page's paper and ink, as the shade mixes them (the design tokens, read once). */
export function pageColours(): { paper: string; ink: string } {
  if (typeof document === "undefined") return { paper: "#fafaf7", ink: "#111111" };
  const style = getComputedStyle(document.documentElement);
  return {
    paper: style.getPropertyValue("--paper").trim() || "#fafaf7",
    ink: style.getPropertyValue("--ink").trim() || "#111111",
  };
}
