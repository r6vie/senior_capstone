import { BOOK_RATIO, type Place } from "./hand";

// The wheel (round 2, docs/design/system.md; the moves in smart-search.md, "How the wheel's books move"): the fan's
// places, and how a change of the results seats its books on them (`arrange`). Search opens with the shelf in rank
// order round the fan; after that the best takes the front and every other book keeps its place if it can. Pure
// numbers, tested without a browser.

export const WHEEL_SIZE = 9;

// Out from the front: scale, distance from the middle (at W = 300) and how much of the height shows (the hand's
// geometry, kept from round 1). One more place past each edge is where a turn feeds books in and lets them go.
const SCALE = [1, 0.96, 0.92, 0.88, 0.85, 0.82];
const OFFSET = [0, 250, 392, 522, 642, 752];
const SHOWN = [0.92, 0.85, 0.78, 0.71, 0.65, 0.6];
const TONE_STEP = 0.04;

/** How many places the fan has on each side for `n` books: the right takes the odd one. */
export function sides(n: number): { right: number; left: number } {
  const right = Math.ceil(Math.max(0, n - 1) / 2);
  return { right, left: Math.max(0, n - 1 - right) };
}

/** Rank to place along the fan: 0 is the front, positive to the right, negative to the left. */
export function stepOf(rank: number, n: number): number {
  const { right } = sides(n);
  if (rank <= right) return rank;
  return -(n - rank);
}

/** The place `step` along the fan (0 the front), for covers `width` wide, standing on the stage's bottom edge. */
export function wheelPlace(step: number, width: number): Place {
  const at = Math.min(Math.abs(step), OFFSET.length - 1);
  const side = Math.sign(step);
  const unit = width / 300;
  const height = width * BOOK_RATIO;
  const pivot = 1900 * unit;
  const scale = SCALE[at] ?? 0.82;
  const angle = side * ((Math.asin(Math.min(1, ((OFFSET[at] ?? 0) * unit) / pivot)) * 180) / Math.PI);
  return {
    x: 0,
    y: 0,
    pivot,
    angle,
    drop: (1 - (SHOWN[at] ?? 0.6)) * height * scale,
    scale,
    tone: at * TONE_STEP,
    z: depthAt(step),
  };
}

export type Move = "none" | "open" | "close" | "out" | "in" | "turn" | "swap";

const same = (a: string[], b: string[]) => a.length === b.length && a.every((id, at) => id === b[at]);

/** How big a change is, as round 2 named it: the spectacles lean the wheel's way on a "turn" (five or more places
 *  differ). */
export function chooseMove(showing: string[], target: string[]): Move {
  if (same(showing, target)) return "none";
  if (target.length > showing.length) return "open";
  if (target.length < showing.length) return "close";
  const gone = showing.filter((id) => !target.includes(id));
  const added = target.filter((id) => !showing.includes(id));
  // One book gone: the rest close up behind it, and the next match comes in at the end.
  if (gone.length === 1 && added.length <= 1) {
    const closed = showing.filter((id) => id !== gone[0]);
    if (same(closed, target.slice(0, closed.length))) return "out";
  }
  // One new book: the rest make room for it, and the last goes.
  if (added.length === 1) {
    const without = target.filter((id) => id !== added[0]);
    if (same(without, showing.slice(0, without.length))) return "in";
  }
  const differ = target.filter((id, at) => showing[at] !== id).length;
  return differ >= 5 ? "turn" : "swap";
}

// ---------- One rule for every change of the results (smart-search.md, "How the wheel's books move") ----------

/** A book on the wheel and its place along the fan (0 the front, positive to the right). */
export type Seat = { id: string; step: number };

/** What a change does: every book's place, the books that travel (all by the same number of places, `turn`), and
 *  the books still in the results that sink where they were and rise in a new place instead. */
export type Seating = {
  seats: Seat[];
  turn: number;
  moves: { id: string; from: number; to: number }[];
  relaid: string[];
};

/** Sinking and rising somewhere else costs as much as travelling this many places. */
const RELAY_COST = 3;

/** The places a fan of `n` books stands on, left to right. */
export function placesFor(n: number): number[] {
  const { right, left } = sides(n);
  return n ? Array.from({ length: left + right + 1 }, (_, at) => at - left) : [];
}

/** Where the books of `target` (ranked, the best first) stand after `showing`. The best is at the front. The books
 *  still in the results turn together by one number of places (often none), so none passes another; a book the turn
 *  would take off the fan, onto the front, or across a front the best rises into, sinks and rises again instead. New
 *  books take the free places, each its `remembered` place for these results if it is free, else the nearest the
 *  front (right before left), in rank order. */
export function arrange(showing: Seat[], target: string[], remembered?: Map<string, number>): Seating {
  const places = placesFor(target.length);
  const on = new Set(places);
  const best = target[0];
  const wanted = new Set(target);
  const kept = showing.filter((seat) => wanted.has(seat.id));
  const shownBest = kept.find((seat) => seat.id === best);
  let chosen: { turn: number; cost: number; moving: Seat[]; relaid: string[] } | null = null;
  for (let turn = -(WHEEL_SIZE - 1); turn <= WHEEL_SIZE - 1; turn++) {
    // The best travels to the front with the others, or sinks and rises there.
    const bestTravels = shownBest !== undefined && shownBest.step + turn === 0;
    const moving: Seat[] = [];
    const relaid: string[] = [];
    for (const seat of kept) {
      const to = seat.step + turn;
      if (seat.id === best) {
        if (!bestTravels) relaid.push(seat.id);
        else moving.push(seat);
        continue;
      }
      const offFan = !on.has(to);
      const ontoFront = to === 0;
      // Across the front while the best rises there: the two would meet.
      const acrossRising = !bestTravels && turn !== 0 && Math.sign(seat.step) !== Math.sign(to);
      if (offFan || ontoFront || acrossRising) relaid.push(seat.id);
      else moving.push(seat);
    }
    // Fewest places travelled and books relaid; of equals, the smaller turn.
    const cost = Math.abs(turn) * moving.length + RELAY_COST * relaid.length + Math.abs(turn) * 0.001;
    if (!chosen || cost < chosen.cost) chosen = { turn, cost, moving, relaid };
  }
  const { turn, moving, relaid } = chosen ?? { turn: 0, moving: [], relaid: [] };
  const seats = new Map<string, number>();
  for (const seat of moving) seats.set(seat.id, seat.step + turn);
  const taken = new Set(seats.values());
  const free = places.filter((place) => !taken.has(place));
  const take = (place: number) => free.splice(free.indexOf(place), 1)[0] as number;
  if (best !== undefined && !seats.has(best)) seats.set(best, take(0));
  // First the books going back to the places these results had them, then the rest by rank.
  for (const id of target) {
    const wish = remembered?.get(id);
    if (!seats.has(id) && wish !== undefined && wish !== 0 && free.includes(wish)) seats.set(id, take(wish));
  }
  for (const id of target) {
    if (seats.has(id)) continue;
    const nearest = [...free].sort((a, b) => Math.abs(a) - Math.abs(b) || b - a)[0] as number;
    seats.set(id, take(nearest));
  }
  return {
    seats: target.map((id) => ({ id, step: seats.get(id) as number })),
    turn: moving.length ? turn : 0,
    moves: turn ? moving.map((seat) => ({ id: seat.id, from: seat.step, to: seat.step + turn })) : [],
    relaid,
  };
}

/** How long a turn of `places` takes: 260ms for one, 90ms more for each further one, up to 530ms. */
export function travelMs(places: number): number {
  return Math.min(530, 260 + 90 * (Math.max(1, Math.abs(places)) - 1));
}

/** The wheel's spring (stiffness 260, damping 22 at 260ms) stretched to `ms`: the same curve, slower, so a long
 *  turn isn't over in the first 250ms with a still tail. */
export function stretched(ms: number): { stiffness: number; damping: number } {
  const slower = 260 / ms;
  return { stiffness: 260 * slower * slower, damping: 22 * slower };
}

/** A book's depth at a place: the front highest, each place out lower, the left a hair under the right. */
export function depthAt(step: number): number {
  const at = Math.min(Math.abs(step), OFFSET.length - 1);
  return 20 - at * 3 - (step < 0 ? 1 : 0);
}

/** A book going: under the books that stay beside it and the one rising in its place. */
export function leavingDepth(step: number): number {
  return 18 - Math.min(Math.abs(step), OFFSET.length - 1) * 3;
}

/** When a travelling book's depth changes: always its nearest place's, so two neighbours swap depth exactly when they
 *  are equally far from the front, and never while one is clearly nearer. `progress(ms)` is its eased progress. */
export function depthPath(
  from: number,
  to: number,
  ms: number,
  progress: (ms: number) => number,
): { z: number; at: number }[] {
  const path = [{ z: depthAt(from), at: 0 }];
  for (let t = 4; t <= ms; t += 4) {
    const near = Math.round(from + (to - from) * progress(t) + 1e-9);
    const z = depthAt(near);
    if (z !== path[path.length - 1]?.z) path.push({ z, at: t });
  }
  return path;
}
