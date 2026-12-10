// Shadow 3 (docs/design/system.md, "The bay and shadow 3", Josef 2026-12-07; a port of docs/design/shelf/tone.py): a
// book has no shadow of its own. Beside it, the backdrop's own dots are drawn bigger and darker, in whole cells, so
// the texture itself darkens. Nothing is layered over the old dots (each cell gets its own paper first), and no dot is
// ever cut at the patch's edge. The rule (Josef): wherever two dot patterns would lie one on the other, the lower one
// darkens instead, on its own grid. Pure numbers, so the maths is tested without a browser.

export type Rgb = [number, number, number];

export function rgbOf(colour: string): Rgb {
  const hex = colour.trim().replace(/^#/, "");
  const full =
    hex.length === 3
      ? hex
          .split("")
          .map((digit) => digit + digit)
          .join("")
      : hex.slice(0, 6);
  return [0, 2, 4].map((at) => Number.parseInt(full.slice(at, at + 2), 16) || 0) as Rgb;
}

/** `t` of `b` into `a`. */
export function mix(a: Rgb, b: Rgb, t: number): Rgb {
  return a.map((value, at) => Math.round(value + ((b[at] ?? 0) - value) * t)) as Rgb;
}

export function hexOf(colour: Rgb): string {
  return `#${colour.map((value) => value.toString(16).padStart(2, "0")).join("")}`;
}

const clamp = (value: number) => Math.max(0, Math.min(1, value));

/** A backdrop of dots: the tile's origin, its step, the dot's visible radius, its colour, and its opacity at a given
 *  y (the backdrops fade up the screen with a mask). The paper and ink are the page's own. */
export type Grid = {
  ox: number;
  oy: number;
  step: number;
  r: number;
  colour: string;
  alpha: (y: number) => number;
  paper: string;
  ink: string;
};

export type Cell = { cx: number; cy: number; r: number; fill: string };

/** The whole cells whose dot centre lies inside the box. */
export function cells(grid: Grid, x0: number, y0: number, x1: number, y1: number): [number, number][] {
  const s = grid.step;
  const found: [number, number][] = [];
  const k0 = Math.floor((x0 - grid.ox) / s);
  const j0 = Math.floor((y0 - grid.oy) / s);
  for (let k = k0; grid.ox + k * s + s / 2 <= x1; k++) {
    const cx = grid.ox + k * s + s / 2;
    if (cx < x0) continue;
    for (let j = j0; grid.oy + j * s + s / 2 <= y1; j++) {
      const cy = grid.oy + j * s + s / 2;
      if (cy >= y0) found.push([cx, cy]);
    }
  }
  return found;
}

/** The dot at shade `s` (0 is the backdrop as it is, 1 the darkest): it grows toward the cell and darkens toward ink,
 *  and a faded upper backdrop gains opacity with it, so the shade reads at any height. */
export function dot(grid: Grid, s: number, y: number): { r: number; fill: string } {
  const a = grid.alpha(y);
  const a2 = a + (1 - a) * 0.8 * s;
  const colour = mix(rgbOf(grid.colour), rgbOf(grid.ink), 0.38 * s);
  // It grows a little; the darkening does most of the work.
  const r = grid.r + (grid.step * 0.39 - grid.r) * s;
  return { r, fill: hexOf(mix(rgbOf(grid.paper), colour, a2)) };
}

/** Whole cells over the box, each at shade(cx, cy). Cells where the shade is nothing are left out, so the backdrop
 *  shows through untouched. */
export function patch(
  grid: Grid,
  box: [number, number, number, number],
  shade: (cx: number, cy: number) => number,
): Cell[] {
  const out: Cell[] = [];
  for (const [cx, cy] of cells(grid, ...box)) {
    const value = shade(cx, cy);
    if (value <= 0.01) continue;
    out.push({ cx, cy, ...dot(grid, Math.min(value, 1), cy) });
  }
  return out;
}

/** A book's shade in the backdrop: beside its right edge, darkest at the edge and fading out over `reach`, coming in
 *  over the book's top 40px (the light falls from the upper left). Cells behind the book are drawn too; the book
 *  hides them. */
export function bookShade(
  grid: Grid,
  x: number,
  top: number,
  w: number,
  h: number,
  reach = 34,
  strength = 1,
): Cell[] {
  const edge = x + w;
  return patch(grid, [edge - 2 * grid.step, top, edge + reach, top + h], (cx, cy) => {
    const d = cx - edge;
    const sx = d > 0 ? clamp(1 - d / reach) ** 0.7 : 1;
    const sy = clamp((cy - top - 4) / 40);
    return sx * sy * strength;
  });
}

/** A risen book's shade (BookHover, row C): the same dots on the same grid, paler and spreading further, as the
 *  board's shadow does from 44px to 58px while its dots shrink from 1.5px to 1.1px. */
export function risenBookShade(grid: Grid, x: number, top: number, w: number, h: number): Cell[] {
  return bookShade(grid, x, top, w, h, 34 * (58 / 44), 1.1 / 1.5);
}

/** An empty place: every whole cell inside it, darker. */
export function slotShade(grid: Grid, x: number, top: number, w: number, h: number, s = 0.6): Cell[] {
  return patch(grid, [x, top, x + w, top + h], () => s);
}

/** The search floor: dots 1.7/2.1px on 7px from its own top, opaque over its lowest 14% and fading to nothing at its
 *  top. Coordinates are the floor's own. */
export function floorGrid(colour: string, height: number, page: { paper: string; ink: string }): Grid {
  return {
    ox: 0,
    oy: 0,
    step: 7,
    r: 1.9,
    colour,
    alpha: (y) => {
      const f = (height - y) / height;
      return f <= 0.14 ? 1 : clamp(1 - (f - 0.14) / 0.86);
    },
    ...page,
  };
}

/** The bay's back: ink dots 1/1.4px on 5px at 16%, fading in over its top 22%. Coordinates are the back's own. */
export function bayGrid(height: number, page: { paper: string; ink: string }): Grid {
  return {
    ox: 0,
    oy: 0,
    step: 5,
    r: 1.2,
    colour: page.ink,
    alpha: (y) => 0.16 * clamp(y / (0.22 * height)),
    ...page,
  };
}
