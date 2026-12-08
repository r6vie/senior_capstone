import type { CSSProperties } from "react";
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
  const s = grid.step;
  return (
    <svg
      className={className ? `tone ${className}` : "tone"}
      style={style}
      aria-hidden="true"
      focusable="false"
    >
      {groups.map((group) => (
        <g key={group.key} className="tone-group" data-hidden={group.hidden || undefined}>
          <g fill={grid.paper}>
            {group.cells.map((cell) => (
              <rect
                key={`${cell.cx},${cell.cy}`}
                x={cell.cx - s / 2 - 0.5}
                y={cell.cy - s / 2 - 0.5}
                width={s + 1}
                height={s + 1}
              />
            ))}
          </g>
          {group.risenCells ? (
            <RisingDots grid={grid} group={group} />
          ) : (
            group.cells.map((cell) => (
              <circle
                key={`${cell.cx},${cell.cy}`}
                cx={cell.cx}
                cy={cell.cy}
                r={cell.r.toFixed(2)}
                fill={cell.fill}
              />
            ))
          )}
        </g>
      ))}
    </svg>
  );
}

/** A shade that rises with its book: every cell of either state, each dot easing between its two sizes and colours
 *  in place (--rise, ui/styles.css), so the dots never move. A cell missing from one state is the backdrop's own dot
 *  there. */
function RisingDots({ grid, group }: { grid: Grid; group: ToneGroup }) {
  const at = (cells: Cell[]) => new Map(cells.map((cell) => [`${cell.cx},${cell.cy}`, cell]));
  const rest = at(group.cells);
  const risen = at(group.risenCells ?? []);
  const keys = [...new Set([...rest.keys(), ...risen.keys()])];
  return (
    <g data-rising="" data-risen={group.risen || undefined}>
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
