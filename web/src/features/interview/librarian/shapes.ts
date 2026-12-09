import { seeded } from "./pen";

// Hand-drawn strokes, a little different every time but the same for the same mark on every render:
// each is seeded from the mark it belongs to. Used as CSS masks, so they take the ink.

type Kind = "under" | "strike";

const VIEW: Record<Kind, [number, number]> = {
  under: [100, 10],
  strike: [100, 8],
};

function wave(random: () => number, y: number, swing: number): string {
  // A pen going left to right: starts a touch off the line, wanders, and lifts at a slight angle.
  const at = (base: number) => (base + (random() - 0.5) * swing).toFixed(1);
  const start = (random() * 3).toFixed(1);
  const end = (97 + random() * 3).toFixed(1);
  return `M${start} ${at(y)}C${(18 + random() * 10).toFixed(1)} ${at(y)} ${(38 + random() * 10).toFixed(1)} ${at(y)} ${(55 + random() * 8).toFixed(1)} ${at(y)}S${(85 + random() * 6).toFixed(1)} ${at(y)} ${end} ${at(y - 0.6)}`;
}

const cache = new Map<string, string>();

/** A `url(...)` for a mask: this mark's own stroke. */
export function strokeOf(kind: Kind, seed: string): string {
  const key = `${kind}:${seed}`;
  const found = cache.get(key);
  if (found) return found;
  const random = seeded(key);
  const [width, height] = VIEW[kind];
  const weight = (2 + random() * 0.6).toFixed(2);
  const paths = [wave(random, kind === "strike" ? 4.2 : 5, kind === "strike" ? 3 : 3.6)];
  const svg = `<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 ${width} ${height}' preserveAspectRatio='none'>${paths
    .map(
      (d) =>
        `<path d='${d}' fill='none' stroke='black' stroke-width='${weight}' stroke-linecap='round' stroke-linejoin='round' vector-effect='non-scaling-stroke'/>`,
    )
    .join("")}</svg>`;
  const url = `url("data:image/svg+xml,${encodeURIComponent(svg)}")`;
  cache.set(key, url);
  return url;
}

/** How square a loop is: 2 is an ellipse; 3 is a flatter oval that hugs a line of words without standing tall over it. */
const SQUARENESS = 3;

/** A pen's loop around a phrase's line, `width` x `height` (the words' line box), in that box's own coordinates: a flat
 *  oval 5px clear of the words at the sides and 3px above and below their box, its radius wobbling about 2.5% and
 *  growing about 3% along the stroke, so the end runs some 22 degrees past its start, outside it (LibMarks; Josef,
 *  2026-12-08: circles are tight, flat, one line). */
export function loopOf(width: number, height: number, seed: string): string {
  const random = seeded(`loop:${seed}`);
  const cx = width / 2;
  const cy = height / 2;
  const rx = width / 2 + 5;
  // 3px above and below the line box, or taller where a long phrase needs it: the corners of its letters (a little
  // inside the line box, which has room above the capitals) stay inside the loop even where the pen's wobble pulls it
  // in, so it never cuts the circled words.
  const [cornerX, cornerY] = [Math.max(0, width / 2 - 2), Math.max(0, height / 2 - 3)];
  const inside = 1 - (cornerX / rx) ** SQUARENESS;
  const ry = Math.max(height / 2 + 3, cornerY / inside ** (1 / SQUARENESS) / 0.97);
  // A pen starts a loop up and to the left of the words, and goes round the top first (clockwise on screen).
  const start = Math.PI * (1.08 + random() * 0.08);
  const sweep = Math.PI * 2 + (22 * Math.PI) / 180;
  const phase = random() * Math.PI * 2;
  const steps = 96;
  const bend = (value: number) => Math.sign(value) * Math.abs(value) ** (2 / SQUARENESS);
  const points: string[] = [];
  for (let step = 0; step <= steps; step++) {
    const along = step / steps;
    const angle = start + sweep * along;
    // The wobble fades out at both ends, so the end always runs outside the start.
    const grow = 1 + 0.03 * along + 0.025 * Math.sin(phase + along * Math.PI * 3) * Math.sin(Math.PI * along);
    points.push(
      `${(cx + rx * grow * bend(Math.cos(angle))).toFixed(1)} ${(cy + ry * grow * bend(Math.sin(angle))).toFixed(1)}`,
    );
  }
  return `M${points.join("L")}`;
}

/** Words a circle may go round: a word or a short phrase on one line (LibMarks). */
export const CIRCLE_WORDS = 4;

/** What is drawn for a mark: a circle round more than a short phrase, or round words that run onto a second line, is
 *  drawn as a highlight, since a loop can only go round one line (Josef, 2026-12-08). */
export function drawnMove(move: string, anchor: string, lines = 1): string {
  if (move !== "circle") return move;
  return lines > 1 || anchor.trim().split(/\s+/).length > CIRCLE_WORDS ? "highlight" : move;
}
