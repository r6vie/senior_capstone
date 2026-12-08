import { describe, expect, it } from "vitest";
import { BOOK_RATIO, leaving, standing, transformOf } from "./hand";
import { wheelPlace } from "./wheel";

describe("a book's place", () => {
  it("drops a leaving book 42% of its height, under more tone", () => {
    const place = wheelPlace(2, 300);
    const gone = leaving(place, 300);
    expect(gone.drop - place.drop).toBeCloseTo(0.42 * 300 * BOOK_RATIO * place.scale);
    expect(gone.tone).toBeGreaterThan(place.tone);
  });

  it("stands a book square, its foot above the stage's bottom edge", () => {
    expect(standing(10, 28, 0.5)).toMatchObject({ x: 10, y: -28, angle: 0, drop: 0, scale: 0.5 });
  });

  it("writes one transform chain for every place, so any two interpolate", () => {
    const chain = (place: Parameters<typeof transformOf>[0]) =>
      transformOf(place).replace(/-?\d+(\.\d+)?/g, "n");
    expect(chain(wheelPlace(4, 300))).toBe(chain(standing(0, 28, 0.6)));
  });
});
