import { describe, expect, it } from "vitest";
import { chooseMove, sides, stepOf, turnFrames, turnTimings, wheelPlace } from "./wheel";

const ids = (from: number, count: number) => Array.from({ length: count }, (_, at) => `b${from + at}`);

describe("the wheel", () => {
  it("puts the best at the front, the next to its right, and the end of the list round on the left", () => {
    expect(sides(9)).toEqual({ right: 4, left: 4 });
    expect(sides(4)).toEqual({ right: 2, left: 1 });
    expect(Array.from({ length: 9 }, (_, rank) => stepOf(rank, 9))).toEqual([0, 1, 2, 3, 4, -4, -3, -2, -1]);
  });

  it("shrinks and tilts the books out from the front, mirrored left and right", () => {
    const front = wheelPlace(0, 300);
    const right = wheelPlace(2, 300);
    const left = wheelPlace(-2, 300);
    expect(front.angle).toBe(0);
    expect(right.scale).toBeLessThan(front.scale);
    expect(right.angle).toBeCloseTo(-left.angle);
    expect(right.z).toBeGreaterThan(left.z);
    expect(front.z).toBeGreaterThan(right.z);
  });

  it("chooses the move from what is showing to the target", () => {
    const now = ids(0, 9);
    expect(chooseMove(now, now)).toBe("none");
    expect(chooseMove(ids(0, 4), ids(0, 6))).toBe("open");
    expect(chooseMove(ids(0, 6), ids(0, 4))).toBe("close");
    // One gone, the rest close up and the next comes in at the end.
    expect(chooseMove(now, [...now.filter((id) => id !== "b3"), "b9"])).toBe("out");
    // One new at the front, the rest make room and the last goes.
    expect(chooseMove(now, ["b9", ...now.slice(0, 8)])).toBe("in");
    expect(chooseMove(now, ids(20, 9))).toBe("turn");
    expect(chooseMove(now, ["b1", "b0", ...now.slice(2)])).toBe("swap");
  });

  it("turns one place a frame until the best is at the front, then settles every book", () => {
    const now = ids(0, 9);
    const target = ids(20, 9);
    const frames = turnFrames(now, target);
    expect(frames.length).toBeGreaterThan(1);
    const last = frames.at(-1) ?? [];
    expect(last.map((slot) => slot.id)).toEqual(target);
    // In the first frame every book that stays moves one place along; one comes in at the right edge.
    const first = frames[0] ?? [];
    expect(first.filter((slot) => slot.from === -1)).toHaveLength(1);
    for (const [rank, slot] of first.entries())
      if (slot.from > 0 && slot.from !== 5) expect(rank).toBe(slot.from - 1);
  });

  it("turns the other way for a delete", () => {
    const frames = turnFrames(ids(0, 9), ids(20, 9), true);
    const first = frames[0] ?? [];
    expect(first[0]?.from).toBe(8);
    expect((frames.at(-1) ?? []).map((slot) => slot.id)).toEqual(ids(20, 9));
  });

  it("keeps a whole turn under 700ms, easing out over its last two frames", () => {
    for (const count of [1, 2, 3, 6, 10, 14]) {
      const times = turnTimings(count);
      expect(times.reduce((sum, ms) => sum + ms, 0)).toBeLessThan(700);
    }
    const times = turnTimings(6);
    expect(times[0]).toBe(160);
    expect(times.at(-1)).toBe(220);
    expect(times.at(-2)).toBe(140);
  });
});
