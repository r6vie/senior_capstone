import { drawnMove, loopOf } from "./shapes";

function pointsOf(path: string): [number, number][] {
  return path
    .slice(1)
    .split("L")
    .map((pair) => pair.split(" ").map(Number) as [number, number]);
}

describe("a circle's loop", () => {
  it("goes round the words, clear of them, and ends past where it began", () => {
    const [width, height] = [120, 24];
    const points = pointsOf(loopOf(width, height, "m1"));
    // Never across the words: clear of their box, give or take its empty corners (2px at the sides, 3px over the
    // capitals).
    for (const [x, y] of points) expect(x < 2 || x > width - 2 || y < 3 || y > height - 3).toBe(true);
    // Flat: no more than 4px over or under the words' box, wobble and all.
    for (const [, y] of points) expect(y > -4.5 && y < height + 4.5).toBe(true);
    // Growing along the stroke: the end is further out than the start.
    const [first, last] = [points[0], points.at(-1)] as [[number, number], [number, number]];
    const out = ([x, y]: [number, number]) =>
      Math.abs((x - width / 2) / (width / 2 + 5)) ** 3 + Math.abs((y - height / 2) / (height / 2 + 3)) ** 3;
    expect(out(last)).toBeGreaterThan(out(first));
    // A whole turn and a bit: past where it began.
    let swept = 0;
    for (let index = 1; index < points.length; index++) {
      const [a, b] = [points[index - 1], points[index]] as [[number, number], [number, number]];
      const turn =
        Math.atan2(b[1] - height / 2, b[0] - width / 2) - Math.atan2(a[1] - height / 2, a[0] - width / 2);
      swept += Math.atan2(Math.sin(turn), Math.cos(turn));
    }
    expect((Math.abs(swept) * 180) / Math.PI).toBeGreaterThan(365);
  });

  it("is the same for the same mark, and different for another", () => {
    expect(loopOf(80, 24, "a")).toBe(loopOf(80, 24, "a"));
    expect(loopOf(80, 24, "a")).not.toBe(loopOf(80, 24, "b"));
  });
});

describe("what a circle is drawn as", () => {
  it("is a loop round a short phrase on one line, and a highlight round anything longer", () => {
    expect(drawnMove("circle", "my own book")).toBe("circle");
    expect(drawnMove("circle", "the whole night shift")).toBe("circle");
    expect(drawnMove("circle", "we counted every single shelf")).toBe("highlight");
    expect(drawnMove("circle", "my own book", 2)).toBe("highlight");
    expect(drawnMove("underline", "we counted every single shelf", 2)).toBe("underline");
  });
});
