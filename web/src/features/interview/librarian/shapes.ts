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
