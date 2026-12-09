import { describe, expect, it } from "vitest";
import { GLIDE_EASE, GLIDE_MS, glideFrame } from "./glide";

// The header's field (right-aligned, 330 wide) and the open field (centred, 720 wide) at 1440, as measured.
const CLOSED = { left: 986.16, top: 18, width: 330, height: 44 };
const OPEN = { left: 360, top: 18, width: 720, height: 44 };

/** Every frame's edges on screen over the glide, at 120 frames a second. */
function edges(from: typeof CLOSED, to: typeof CLOSED, anchor: { left: number; top: number }, pixel = 1) {
  const frames = [];
  for (let at = 0; at <= GLIDE_MS; at += 1000 / 120) {
    const f = glideFrame(at / GLIDE_MS, from, to, anchor, pixel);
    // Where the box is drawn: its laid-out place (which follows its width) plus the translate.
    const laid = to.left + anchor.left * (f.width - to.width);
    frames.push({ left: laid + f.x, right: laid + f.x + f.width, top: to.top + f.y, width: f.width, x: f.x });
  }
  return frames;
}

function oneWay(values: number[]) {
  const steps = values.slice(1).map((v, i) => v - (values[i] as number));
  return steps.every((s) => s >= -1e-9) || steps.every((s) => s <= 1e-9);
}

describe("the search field's glide (Josef 2026-12-08: it stuttered, and vibrated as it arrived)", () => {
  it("takes twice the dissolve's 220ms", () => {
    expect(GLIDE_MS).toBe(440);
  });

  it("starts gently: no leap on the first frames", () => {
    // The old curve covered about two fifths of the way in its first 25ms.
    expect(GLIDE_EASE(25 / GLIDE_MS)).toBeLessThan(0.03);
    expect(GLIDE_EASE(0.5)).toBeGreaterThan(0.5);
    expect(GLIDE_EASE(1)).toBe(1);
  });

  for (const [name, from, to, anchor] of [
    ["opening (centred, its left fixed)", CLOSED, OPEN, { left: 0, top: 0 }],
    ["closing (right-aligned in the header's row)", OPEN, CLOSED, { left: -1, top: 0 }],
  ] as const) {
    for (const pixel of [1, 2]) {
      it(`${name} at ${pixel}x: every edge on a whole device pixel, each moving one way only`, () => {
        const frames = edges(from, to, anchor, pixel);
        for (const f of frames) {
          for (const v of [f.left, f.right, f.top])
            expect(Math.abs(v * pixel - Math.round(v * pixel))).toBeLessThan(1e-6);
        }
        expect(oneWay(frames.map((f) => f.left))).toBe(true);
        expect(oneWay(frames.map((f) => f.right))).toBe(true);
        expect(oneWay(frames.map((f) => f.top))).toBe(true);
        // It starts where the field was and ends where it goes, to the pixel.
        expect(Math.abs((frames[0]?.left ?? 0) - from.left)).toBeLessThanOrEqual(0.5);
        expect(Math.abs((frames.at(-1)?.left ?? 0) - to.left)).toBeLessThanOrEqual(0.5);
        expect(Math.abs((frames.at(-1)?.right ?? 0) - (to.left + to.width))).toBeLessThanOrEqual(0.5);
      });
    }
  }
});
