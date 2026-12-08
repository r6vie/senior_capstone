import { BOOK_RATIO, type Place } from "./hand";

// The wheel of round 2 (docs/design/system.md, "Build handoff: Librarian search, round 2", 3): one ranked list round
// the fan, the best at the front, the next to its right and onwards, the end of the list coming round on the left, so
// books never pass each other. Each key gives the wheel a new target, and the move to it is chosen by comparing the
// two: open or close, out, in, a turn, or swaps. Pure numbers, tested without a browser.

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
    z: 20 - at * 2 - (side < 0 ? 1 : 0),
  };
}

export type Move = "none" | "open" | "close" | "out" | "in" | "turn" | "swap";

const same = (a: string[], b: string[]) => a.length === b.length && a.every((id, at) => id === b[at]);

/** The move from what is showing to the new target (system.md, round 2, 3, "Choosing the move"). */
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

/** One place in a frame of a turn: the book, and the rank it came from in the frame before (-1: it comes in). */
export type Slot = { id: string; from: number };

/** A turn, step by step: every book moves one place along the arc, the leftmost goes off the edge, and the next of
 *  the target comes in at the right edge, until the best stands at the front. The left side is then the target's
 *  too (the last frame). `back` turns the other way, for a delete: books step right and come in on the left. Books
 *  already on their way to the front (the front and the right side, or the left side going back) are not fed in
 *  again. */
export function turnFrames(showing: string[], target: string[], back = false): Slot[][] {
  const n = showing.length;
  if (!n || n !== target.length) return [target.map((id) => ({ id, from: showing.indexOf(id) }))];
  const { right, left } = sides(n);
  const best = target[0];
  const frames: Slot[][] = [];
  let now = [...showing];
  const coming = new Set(back ? [now[0], ...now.slice(right + 1)] : now.slice(0, right + 1));
  const order = back ? [target[0], ...target.slice(1).reverse()] : target;
  const feed = order.filter((id) => !coming.has(id));
  for (let step = 0; step < n + 1 && now[0] !== best; step++) {
    // Nothing left to feed in: the last frame puts every book in its place.
    const fed = feed.shift();
    if (!fed) break;
    const next = new Array<Slot>(n);
    if (!back) {
      // Rank r moves to r - 1; the front goes round to the left's last place; the leftmost (rank right + 1) goes.
      for (let rank = 1; rank < n; rank++)
        if (rank !== right + 1) next[rank - 1] = { id: now[rank] as string, from: rank };
      next[n - 1] = { id: now[0] as string, from: 0 };
      next[right] = { id: fed, from: -1 };
    } else {
      // Rank r moves to r + 1; the left's last comes round to the front; the rightmost (rank `right`) goes.
      for (let rank = 0; rank < n - 1; rank++)
        if (rank !== right) next[rank + 1] = { id: now[rank] as string, from: rank };
      next[0] = { id: now[n - 1] as string, from: n - 1 };
      next[left ? right + 1 : 0] = { id: fed, from: -1 };
    }
    now = next.map((slot) => slot.id);
    frames.push(next);
  }
  if (!same(now, target)) {
    const last = now;
    frames.push(target.map((id, rank) => ({ id, from: last[rank] === id ? rank : last.indexOf(id) })));
  }
  return frames;
}

/** How long each frame of a turn takes: the first 160ms, the middle ones 90ms, the last two easing out, under 700ms
 *  in all. */
export function turnTimings(frames: number): number[] {
  if (frames <= 1) return [260];
  const times: number[] = Array.from({ length: frames }, (_, at) => (at === 0 ? 160 : 90));
  times[frames - 1] = 220;
  if (frames > 2) times[frames - 2] = 140;
  let total = times.reduce((sum, ms) => sum + ms, 0);
  // A long turn tightens its middle so the whole stays under 700ms.
  for (let at = 1; total > 690 && at < frames - 2; at++) {
    const cut = Math.min((times[at] ?? 0) - 50, total - 690);
    times[at] = (times[at] ?? 0) - cut;
    total -= cut;
  }
  // Still too long (a turn round most of the wheel): every frame gives a share.
  if (total > 690) return times.map((ms) => Math.floor((ms * 690) / total));
  return times;
}
