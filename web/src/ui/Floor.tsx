import type { CSSProperties } from "react";
import "./Floor.css";

// The interview's ground (InterviewA, InterviewEnd; approved by Josef 2026-12-07): dot tone rising from the foot of the
// screen and fading out upward. It stays under the answer box for the whole interview, and on the reveal it eases to
// the cover's colour, its dots a little larger, keeping the same fade. The Design studio stands its book on it too.

export function Floor({
  halo,
  className,
  style,
}: {
  /** The cover's colour. Set, the ink dots give way to dots in it; a change of colour eases to the new one. */
  halo?: string | null;
  className?: string;
  style?: CSSProperties;
}) {
  return (
    <div
      className={className ? `floor ${className}` : "floor"}
      data-halo={halo ? true : undefined}
      style={{ ...(halo ? { "--halo": halo } : {}), ...style } as CSSProperties}
      aria-hidden="true"
    >
      <span className="floor-ink" />
      <span className="floor-halo" />
    </div>
  );
}
