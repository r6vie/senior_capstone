import type { CSSProperties } from "react";
import type { Cell, Grid } from "./shade";

// Shadow 3 drawn: one SVG per backdrop, in the backdrop's own coordinates, holding a group of whole cells per book (or
// per empty place). Each cell's paper overlaps its neighbours by half a pixel, so no hairline seams show between
// cells. A book that moves hides its group while it travels, and it fades back in on landing (120ms).

export type ToneGroup = { key: string; cells: Cell[]; hidden?: boolean };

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
          {group.cells.map((cell) => (
            <circle
              key={`${cell.cx},${cell.cy}`}
              cx={cell.cx}
              cy={cell.cy}
              r={cell.r.toFixed(2)}
              fill={cell.fill}
            />
          ))}
        </g>
      ))}
    </svg>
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
