// The search field's glide between the header's right and the centre (Josef 2026-12-08: it stuttered on the way and
// vibrated as it arrived). Two causes, both answered here:
// - Its width is laid out, which lands on whole pixels, while a transform lands anywhere: animated together, the
//   field's contents (the Esc key, the ×, the words) shimmered a pixel against its border in the slow last frames.
//   Here every frame's offset and size are whole device pixels, so the border and everything in it move as one, and
//   each only ever moves one way.
// - The move's clock started as search mounted, a frame's work ahead of the first painted frame, so the glide
//   jumped two fifths of the way at once. Here it starts at the first frame the browser paints.

/** The glide, twice the dissolve it runs with: slower reads smoother. */
export const GLIDE_MS = 440;

/** A CSS cubic-bezier(x1, y1, x2, y2) as a function of progress. */
export function bezier(x1: number, y1: number, x2: number, y2: number): (t: number) => number {
  const at = (a: number, b: number, s: number) => 3 * a * s * (1 - s) ** 2 + 3 * b * s * s * (1 - s) + s ** 3;
  const slope = (a: number, b: number, s: number) =>
    3 * a * (1 - s) ** 2 + 6 * (b - a) * s * (1 - s) + 3 * (1 - b) * s * s;
  return (t) => {
    if (t <= 0) return 0;
    if (t >= 1) return 1;
    // Newton's method on x(s) = t, then bisection if it wanders.
    let s = t;
    for (let i = 0; i < 8; i++) {
      const dx = at(x1, x2, s) - t;
      const d = slope(x1, x2, s);
      if (Math.abs(dx) < 1e-6) return at(y1, y2, s);
      if (Math.abs(d) < 1e-6) break;
      s -= dx / d;
    }
    let lo = 0;
    let hi = 1;
    s = t;
    for (let i = 0; i < 30; i++) {
      const x = at(x1, x2, s);
      if (Math.abs(x - t) < 1e-6) break;
      if (x < t) lo = s;
      else hi = s;
      s = (lo + hi) / 2;
    }
    return at(y1, y2, s);
  };
}

/** Starts gently and settles slowly: no leap on the first frame, no crawl of sub-pixel steps at the end. */
export const GLIDE_EASE = bezier(0.35, 0, 0.2, 1);

/** A box on screen. */
export type Box = { left: number; top: number; width: number; height: number };

/** How a field's laid-out place follows its width and height: its left moves `left` px per px of width (0 when its
 * left is fixed, -1 when its right is, -0.5 centred), its top likewise. */
export type Anchor = { left: number; top: number };

/** What the field is given at `t` (0..1 of the glide): its size and the translate from its laid-out place. Its four
 * edges on screen each go one way only, from `from` to `to`, on whole device pixels; the size and the offset follow
 * from them, so the border and the contents always land on the same pixels. */
export function glideFrame(t: number, from: Box, to: Box, anchor: Anchor, pixel = 1) {
  const e = GLIDE_EASE(t);
  const snap = (value: number) => Math.round(value * pixel) / pixel;
  const lerp = (a: number, b: number) => a + (b - a) * e;
  const left = snap(lerp(from.left, to.left));
  const right = snap(lerp(from.left + from.width, to.left + to.width));
  const top = snap(lerp(from.top, to.top));
  const bottom = snap(lerp(from.top + from.height, to.top + to.height));
  const width = right - left;
  const height = bottom - top;
  // Where the layout puts a box this size, and the translate from there.
  const laidLeft = to.left + anchor.left * (width - to.width);
  const laidTop = to.top + anchor.top * (height - to.height);
  return { left, top, width, height, x: left - laidLeft, y: top - laidTop };
}

/** Glides `element` from `from` to `to` (its end place, as laid out). Returns a stop that leaves it at its end. */
export function glide(element: HTMLElement, from: Box, to: Box, anchor: Anchor): () => void {
  const pixel = window.devicePixelRatio || 1;
  const style = element.style;
  const put = (t: number) => {
    const frame = glideFrame(t, from, to, anchor, pixel);
    style.transform = `translate(${frame.x}px, ${frame.y}px)`;
    style.width = `${frame.width}px`;
    style.height = `${frame.height}px`;
  };
  const done = () => {
    style.removeProperty("transform");
    style.removeProperty("width");
    style.removeProperty("height");
    if (element.hasAttribute("data-gliding")) {
      element.removeAttribute("data-gliding");
      element.dispatchEvent(new Event("glideend"));
    }
  };
  // What measures itself against the field's size waits for its end size, not every frame of the way (Prompt.tsx).
  element.setAttribute("data-gliding", "");
  // Held at the start until the first painted frame.
  put(0);
  let start: number | null = null;
  let frame = requestAnimationFrame(function step(now) {
    if (start === null) start = now;
    const t = Math.min(1, (now - start) / GLIDE_MS);
    if (t < 1) {
      put(t);
      frame = requestAnimationFrame(step);
    } else done();
  });
  return () => {
    cancelAnimationFrame(frame);
    done();
  };
}
