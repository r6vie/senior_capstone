import { describe, expect, it } from "vitest";
import { BOOK_RATIO, handPlace, leaving, shelfPlace, slotOf, transformOf } from "./hand";

describe("the hand", () => {
  it("puts the best fit in the middle, then right, left, right, left", () => {
    expect([0, 1, 2, 3, 4, 5, 6, 7, 8].map(slotOf)).toEqual([
      { step: 0, side: -1 },
      { step: 1, side: 1 },
      { step: 1, side: -1 },
      { step: 2, side: 1 },
      { step: 2, side: -1 },
      { step: 3, side: 1 },
      { step: 3, side: -1 },
      { step: 4, side: 1 },
      { step: 4, side: -1 },
    ]);
  });

  it("stands the front book upright, on top, untoned, with .92 of it showing", () => {
    const front = handPlace(0, 300);
    expect(front.angle).toBe(-0);
    expect(front.scale).toBe(1);
    expect(front.tone).toBe(0);
    expect(front.drop).toBeCloseTo(0.08 * 300 * BOOK_RATIO);
    expect(front.z).toBeGreaterThan(handPlace(1, 300).z);
  });

  it("turns each step out about the pivot until its middle stands at the board's distance", () => {
    const pivot = 1900;
    for (const [rank, offset, scale, tone] of [
      [1, 250, 0.96, 0.04],
      [3, 392, 0.92, 0.08],
      [5, 522, 0.88, 0.12],
      [8, 642, 0.85, 0.16],
    ] as const) {
      const place = handPlace(rank, 300);
      expect(place.pivot).toBe(pivot);
      expect(Math.abs(pivot * Math.sin((place.angle * Math.PI) / 180))).toBeCloseTo(offset);
      expect(place.scale).toBe(scale);
      expect(place.tone).toBeCloseTo(tone);
    }
    expect(handPlace(1, 300).angle).toBeGreaterThan(0);
    expect(handPlace(2, 300).angle).toBeLessThan(0);
  });

  it("keeps the same angles for a phone's smaller covers", () => {
    expect(handPlace(3, 196).angle).toBeCloseTo(handPlace(3, 300).angle);
    expect(handPlace(3, 196).pivot).toBeCloseTo((1900 * 196) / 300);
  });

  it("drops a leaving book 42% of its height, under more tone", () => {
    const place = handPlace(2, 300);
    const gone = leaving(place, 300);
    expect(gone.drop - place.drop).toBeCloseTo(0.42 * 300 * BOOK_RATIO * place.scale);
    expect(gone.tone).toBeGreaterThan(place.tone);
  });

  it("makes room on the shelf after the open book", () => {
    const opts = { width: 300, scale: 0.5, gap: 10, start: 0, ledge: 100, room: 200, after: 1 };
    const [a, b, c] = [0, 1, 2].map((index) => shelfPlace(index, opts).x);
    expect((b ?? 0) - (a ?? 0)).toBe(160);
    expect((c ?? 0) - (b ?? 0)).toBe(360);
    expect(shelfPlace(0, opts).y).toBe(-100);
  });

  it("writes one transform chain for every place, so any two interpolate", () => {
    const chain = (place: Parameters<typeof transformOf>[0]) =>
      transformOf(place).replace(/-?\d+(\.\d+)?/g, "n");
    expect(chain(handPlace(4, 300))).toBe(
      chain(shelfPlace(0, { width: 300, scale: 1, gap: 0, start: 0, ledge: 0, room: 0, after: 0 })),
    );
  });
});
