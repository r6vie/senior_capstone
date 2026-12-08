// Where each book of the search sits: one chain of transforms for every place (the wheel's in wheel.ts, the row's
// and the riser's in WheelSearch), so moving between any two is one smooth interpolation, always from where it was.
// Pure numbers, tested without a browser.

/** The cover's shape: the shelf book is 176 × 257. */
export const BOOK_RATIO = 257 / 176;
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

/** A book leaving: it drops by 42% of its height, under tone. */
export function leaving(place: Place, width: number): Place {
  return {
    ...place,
    drop: place.drop + 0.42 * width * BOOK_RATIO * place.scale,
    tone: Math.min(1, place.tone + 0.3),
  };
}

/** Square to you at `scale` of the hand's cover, its bottom centre `x` from the stage's middle and `lift` above the
 *  stage's bottom edge. */
export function standing(x: number, lift: number, scale = 1, z = 40): Place {
  return { x, y: -lift, pivot: 0, angle: 0, drop: 0, scale, tone: 0, z };
}
