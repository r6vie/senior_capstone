// Where each book of the search sits (docs/design/system.md, "Build handoff: Librarian search", 3–5). Pure numbers,
// so the layout is tested without a browser. Every place is the same chain of transforms, so moving between any two
// is one smooth interpolation: a book slides along the fan, lifts out of it, or floats onto the shelf, always from
// where it was.

/** The cover's shape: the shelf book is 176 × 257. */
export const BOOK_RATIO = 257 / 176;
/** The hand holds nine books. */
export const HAND_SIZE = 9;

// Out from the middle: scale, distance from the middle (at W = 300) and how much of the height shows.
const SCALE = [1, 0.96, 0.92, 0.88, 0.85];
const OFFSET = [0, 250, 392, 522, 642];
const SHOWN = [0.92, 0.85, 0.78, 0.71, 0.65];
/** Each step out from the middle adds this much dot tone. */
const TONE_STEP = 0.04;

export type Place = {
  /** The whole book moved, after everything else (px). */
  x: number;
  y: number;
  /** Turned about a point this far below the stage's bottom edge. */
  pivot: number;
  angle: number;
  /** Lowered after scaling, so only part of the book shows above the bottom edge. */
  drop: number;
  scale: number;
  /** Dot tone over the cover, 0–1. */
  tone: number;
  /** Stacking: the best fit is on top. */
  z: number;
};

/** The book's transform, about its bottom centre, which sits at the stage's bottom centre. */
export function transformOf(place: Place): string {
  const { x, y, pivot, angle, drop, scale } = place;
  return (
    `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px) translate(0px, ${pivot.toFixed(1)}px) ` +
    `rotate(${angle.toFixed(3)}deg) translate(0px, ${(-pivot).toFixed(1)}px) ` +
    `translate(0px, ${drop.toFixed(1)}px) scale(${scale.toFixed(4)})`
  );
}

/** Rank to slot: the best fit in the middle, then right, left, right, left out to the edges. */
export function slotOf(rank: number): { step: number; side: 1 | -1 } {
  const step = Math.ceil(rank / 2);
  return { step, side: rank % 2 === 1 ? 1 : -1 };
}

/** The place of the book ranked `rank` (0 is the best fit) in a hand of covers `width` wide. */
export function handPlace(rank: number, width: number): Place {
  const { step, side } = slotOf(rank);
  const unit = width / 300;
  const height = width * BOOK_RATIO;
  const pivot = 1900 * unit;
  const offset = OFFSET[step] ?? OFFSET[OFFSET.length - 1] ?? 0;
  const scale = SCALE[step] ?? 0.85;
  const shown = SHOWN[step] ?? 0.65;
  // Turned until its middle stands `offset` out from the hand's middle.
  const angle = side * ((Math.asin(Math.min(1, (offset * unit) / pivot)) * 180) / Math.PI);
  return {
    x: 0,
    y: 0,
    pivot,
    angle,
    drop: (1 - shown) * height * scale,
    scale,
    tone: step * TONE_STEP,
    z: 20 - rank,
  };
}

/** A book leaving the hand: it drops by 42% of its height, under tone. */
export function leaving(place: Place, width: number): Place {
  return {
    ...place,
    drop: place.drop + 0.42 * width * BOOK_RATIO * place.scale,
    tone: Math.min(1, place.tone + 0.3),
  };
}

/** The whole hand moved and toned, as when a pick lifts out (left and down) or a question waits over it. */
export function shifted(place: Place, by: { x: number; y: number; tone: number }): Place {
  return { ...place, x: place.x + by.x, y: place.y + by.y, tone: place.tone + by.tone };
}

/** Square to you at `scale` of the hand's cover, its bottom centre `x` from the stage's middle and `lift` above the
 *  stage's bottom edge. */
export function standing(x: number, lift: number, scale = 1, z = 40): Place {
  return { x, y: -lift, pivot: 0, angle: 0, drop: 0, scale, tone: 0, z };
}

/** On the shelf: in a row on the ledge, the same order as the hand, at `scale` of the hand's size. */
export function shelfPlace(
  index: number,
  opts: {
    width: number;
    scale: number;
    gap: number;
    start: number;
    ledge: number;
    room: number;
    after: number;
  },
): Place {
  const { width, scale, gap, start, ledge, room, after } = opts;
  const step = width * scale + gap;
  // Books after the open one move along to make room for its page.
  const x = start + index * step + width * scale * 0.5 + (index > after ? room : 0);
  return { x, y: -ledge, pivot: 0, angle: 0, drop: 0, scale, tone: 0, z: 30 - index };
}
