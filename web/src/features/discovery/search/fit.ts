import { BOOK_RATIO } from "./hand";

// How search fits a window's height (Josef 2026-12-08: in a short window the wheel rode up over the line and the
// spectacles). The wheel stands on the window's bottom edge with its front book 92% in view, and everything above it
// (the line, the spectacles, a visitor's Join) is a stack hanging from the header. When the two would meet, they give
// way in one order, each only as far as it must:
//   1. the stack closes up toward the header and its type and spectacles get smaller (`squeeze`, 0 to 1);
//   2. then the books get smaller, down to `minW`;
//   3. then the line goes, and the field's own prompt asks instead (as it does when a phone's keyboard lifts the
//      wheel); the books stay at `minW`. A visitor's line and Join stay. Below that (a window under about 330px
//      for a member, 400 for a visitor) the books keep their smallest size and reach up under the stack.
// While the Librarian's question is up, the panel is the stack (it closes up by the window's height, in CSS), and the
// books get smaller to stand clear under it. In the question scene, the wheel sinks rather than meet the panel
// (`underPanel`): the panel is where the member acts, so nothing covers it.
// A layout reads `squeeze` to place its stack (`between` its roomy and its tight numbers) and draws its books `W` wide.

/** The front book's share in view, standing on the bottom edge (wheel.ts, SHOWN[0]). */
const FRONT_SHOWN = 0.92;

/** The page y the front book's top may rise to, at the most, with the stack above it as it is drawn. */
export type Stack = {
  /** The stack at its design places and sizes. */
  roomy: number;
  /** Closed up toward the header, at its smallest. */
  tight: number;
  /** Closed up, without the line; absent where the line never goes. Its books stay at their smallest. */
  lineless?: number;
};

export type Fit = {
  /** How far the stack has closed up: 0 at its design places, 1 at its tightest. */
  squeeze: number;
  /** The wheel's covers are drawn this wide. */
  W: number;
  /** The line is on show. */
  line: boolean;
};

/** The height the front book takes above the bottom edge, for covers `W` wide. */
export const frontHeight = (W: number) => FRONT_SHOWN * W * BOOK_RATIO;

/** `roomy` at no squeeze, `tight` at full squeeze. */
export const between = (roomy: number, tight: number, squeeze: number) => roomy + (tight - roomy) * squeeze;

/** The fit for a page `pageH` tall (the window under nothing: the header is part of the page). */
export function fitStage(pageH: number, stack: Stack, designW: number, minW: number): Fit {
  if (pageH <= 0) return { squeeze: 0, W: designW, line: true };
  const top = pageH - frontHeight(designW);
  if (top >= stack.roomy) return { squeeze: 0, W: designW, line: true };
  if (top >= stack.tight)
    return { squeeze: (stack.roomy - top) / (stack.roomy - stack.tight), W: designW, line: true };
  const W = Math.floor((pageH - stack.tight) / (FRONT_SHOWN * BOOK_RATIO));
  if (W >= minW) return { squeeze: 1, W, line: true };
  // At their smallest the books stay so; the line goes rather than meet them, where it may.
  return { squeeze: 1, W: minW, line: stack.lineless === undefined };
}

/** Under the Librarian's question, page y: where the front book's top would stand, where the panel ends, and where the
 * window ends. The wheel sinks only as far as it must to keep `gap` under the panel, but its front book's top always
 * shows (`shown` px); a hovered choice lifts its books by `lift`, and by as much as the wheel sank, but only up to
 * `clear` under the panel. */
export function underPanel(
  frontTop: number,
  panelBottom: number,
  windowBottom: number,
  { gap, shown, lift, clear }: { gap: number; shown: number; lift: number; clear: number },
): { sink: number; lift: number } {
  const sink = Math.max(0, Math.min(panelBottom + gap - frontTop, windowBottom - shown - frontTop));
  return { sink, lift: Math.min(lift + sink, Math.max(0, frontTop + sink - panelBottom - clear)) };
}
