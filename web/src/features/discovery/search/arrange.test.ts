import { describe, expect, it } from "vitest";
import { springAt } from "./motion";
import { arrange, depthAt, depthPath, placesFor, type Seat, stepOf, stretched, travelMs } from "./wheel";

// smart-search.md, "How the wheel's books move": the best at the front, the books still in the results turn together
// by one number of places (often none), new books fill the free places.

/** A fan laid out in rank order, as search opens. */
const ranked = (ids: string[]): Seat[] => ids.map((id, rank) => ({ id, step: stepOf(rank, ids.length) }));
const at = (seats: Seat[]) => Object.fromEntries(seats.map((seat) => [seat.id, seat.step]));
const ids = (from: number, count: number) => Array.from({ length: count }, (_, i) => `b${from + i}`);

/** The rules every arrangement keeps, whatever the change. */
function holds(showing: Seat[], target: string[]) {
  const { seats, moves, relaid, turn } = arrange(showing, target);
  // Every travelling book goes the same number of places, so they keep their spacing.
  for (const move of moves) expect(move.to - move.from).toBe(turn);
  // Every book of the results has a place of the fan, one each, and the best is at the front.
  expect(seats.map((seat) => seat.id)).toEqual(target);
  expect([...seats.map((seat) => seat.step)].sort((a, b) => a - b)).toEqual(placesFor(target.length));
  if (target.length) expect(at(seats)[target[0] as string]).toBe(0);
  // The books that stay on the fan keep their order along it: none passes another.
  const was = at(showing);
  const staying = seats
    .filter((seat) => seat.id in was && !relaid.includes(seat.id))
    .sort((a, b) => (was[a.id] as number) - (was[b.id] as number));
  for (let i = 1; i < staying.length; i++)
    expect(staying[i]?.step).toBeGreaterThan(staying[i - 1]?.step as number);
  // What moves is reported as moving.
  for (const seat of staying)
    if (seat.step !== was[seat.id])
      expect(moves).toContainEqual({ id: seat.id, from: was[seat.id], to: seat.step });
  return { seats, moves, relaid, turn };
}

describe("the wheel's arrangement", () => {
  it("moves nothing when the results are the same books", () => {
    const shown = ranked(ids(0, 9));
    const { moves, relaid, seats } = holds(shown, ids(0, 9));
    expect(moves).toEqual([]);
    expect(relaid).toEqual([]);
    expect(at(seats)).toEqual(at(shown));
  });

  it("keeps every book in its place when one leaves and one arrives, even if their ranks shift", () => {
    const shown = ranked(ids(0, 9));
    // b3 is gone, b9 is new and ranks second: everyone else stays put, b9 takes b3's place.
    const { seats, moves } = holds(shown, ["b0", "b9", "b1", "b2", "b4", "b5", "b6", "b7", "b8"]);
    expect(moves).toEqual([]);
    expect(at(seats).b9).toBe(at(shown).b3);
  });

  it("turns a small fan to bring a best already on show to the front", () => {
    // b1 (one to the right) is now the best: the fan turns one place left; b2 would go off the left edge, so it
    // sinks and rises in the free place.
    const { seats, turn, relaid } = holds(ranked(ids(0, 3)), ["b1", "b0", "b2"]);
    expect(turn).toBe(-1);
    expect(at(seats)).toEqual({ b1: 0, b0: -1, b2: 1 });
    expect(relaid).toEqual(["b2"]);
  });

  it("on a full fan, lets the new best rise at the front rather than turn every book", () => {
    const { turn, relaid } = holds(ranked(ids(0, 9)), ["b1", ...ids(0, 1), ...ids(2, 7)]);
    expect(turn).toBe(0);
    expect(relaid.sort()).toEqual(["b0", "b1"]);
  });

  it("never sends a book across the front while the best rises there", () => {
    // Two books, the kept one on the left, the best new: the fan of two is the front and its right, so the kept
    // book would cross the rising best. It sinks and rises on the right instead.
    const { seats, relaid } = holds(
      [
        { id: "a", step: -1 },
        { id: "x", step: 0 },
      ],
      ["new", "a"],
    );
    expect(at(seats)).toEqual({ new: 0, a: 1 });
    expect(relaid).toEqual(["a"]);
  });

  it("puts books back where these results had them, when their places are free", () => {
    const remembered = new Map([
      ["b9", -3],
      ["b8", 2],
    ]);
    const { seats } = arrange(ranked(ids(20, 3)), ["b7", "b8", "b9"], remembered);
    // b7 is the best (the front), b8 and b9 have the places they had.
    expect(at(seats)).toEqual({ b7: 0, b8: 1, b9: -1 });
    const full = arrange(ranked(ids(20, 9)), ids(1, 9), remembered);
    expect(at(full.seats).b9).toBe(-3);
    expect(at(full.seats).b8).toBe(2);
  });

  it("closes a shrinking fan in only as far as it must", () => {
    const shown = ranked(ids(0, 9));
    // Four books left, the front one still the best: the three others close in from where they were.
    const { seats } = holds(shown, ["b0", "b1", "b8", "b2"]);
    expect(at(seats)).toEqual({ b0: 0, b1: 1, b2: 2, b8: -1 });
  });

  it("opens a growing fan around the books already there", () => {
    const shown = ranked(ids(0, 3));
    const { seats, moves } = holds(shown, ids(0, 9));
    expect(moves).toEqual([]);
    expect(at(seats)).toMatchObject(at(shown));
  });

  it("fills an all-new fan in rank order from the front, right before left", () => {
    const { seats } = holds(ranked(ids(0, 9)), ids(20, 9));
    expect(seats.map((seat) => seat.step)).toEqual([0, 1, -1, 2, -2, 3, -3, 4, -4]);
  });

  it("relays a book rather than send it round most of the wheel", () => {
    // The best was at the far left: walking the whole fan four places would move every book; it rises at the front.
    const shown = ranked(ids(0, 9));
    const { relaid, moves } = holds(shown, ["b5", ...ids(0, 5), ...ids(6, 3)]);
    expect(relaid.sort()).toEqual(["b0", "b5"]);
    expect(moves).toEqual([]);
  });

  it("keeps its rules through any run of changes", () => {
    let seed = 7;
    const random = () => {
      seed = (seed * 16807) % 2147483647;
      return seed / 2147483647;
    };
    let shown = ranked(ids(0, 9));
    for (let round = 0; round < 400; round++) {
      const pool = ids(0, 16).filter(() => random() < 0.6);
      const target = pool.sort(() => random() - 0.5).slice(0, 9);
      const { seats } = holds(shown, target);
      shown = seats;
    }
  });

  it("gives a long turn more time, on the same spring stretched, never past 530ms", () => {
    expect(travelMs(1)).toBe(260);
    expect(travelMs(-3)).toBe(440);
    expect(travelMs(8)).toBe(530);
    // Half way comes proportionally later: the move is slower, not a quick move and a still tail.
    const half = (ms: number) => {
      const { stiffness, damping } = stretched(ms);
      let t = 0;
      while (springAt(t / 1000, stiffness, damping) < 0.5) t++;
      return t;
    };
    expect(half(520) / half(260)).toBeCloseTo(2, 1);
  });

  it("changes a travelling book's depth only when it and its neighbour are equally far from the front", () => {
    const ms = 260;
    const { stiffness, damping } = stretched(ms);
    const progress = (t: number) => springAt(t / 1000, stiffness, damping);
    // A turn one place left: a goes from the front to the left, b from the right to the front.
    const a = depthPath(0, -1, ms, progress);
    const b = depthPath(1, 0, ms, progress);
    const depth = (path: { z: number; at: number }[], t: number) =>
      path.filter((step) => step.at <= t).at(-1)?.z;
    for (let t = 0; t <= ms; t += 2) {
      const posA = -progress(t);
      const posB = 1 - progress(t);
      if (Math.abs(posA) < Math.abs(posB) - 0.02) expect(depth(a, t)).toBeGreaterThan(depth(b, t) as number);
      if (Math.abs(posB) < Math.abs(posA) - 0.02) expect(depth(b, t)).toBeGreaterThan(depth(a, t) as number);
    }
    expect(depth(b, ms)).toBe(depthAt(0));
  });
});
