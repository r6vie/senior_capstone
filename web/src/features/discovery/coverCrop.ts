/** A 3D book's front (HeroBook) shows its art cropped: the painting runs on round the spine. A book screen's flying
 *  cover starts with that same crop, its art where it sits on the 3D front, and eases out to the whole cover as it
 *  flies, so nothing changes in the art at the hand-off (Josef 2026-12-09). The transform for the flying cover's art
 *  (transform-origin 0 0) that puts it there; null when the book pressed isn't a 3D front.
 *
 *  `flying` and `art` are the flying cover and its art as drawn now, without the crop; `book` is the book pressed. */
export function cropLike(flying: HTMLElement, art: HTMLElement, book: Element | null): string | null {
  const front = book?.closest(".b3-front");
  if (!front) return null;
  const cover = front.querySelector(".book-cover")?.getBoundingClientRect();
  const painted = front.querySelector(".book-art")?.getBoundingClientRect();
  const box = flying.getBoundingClientRect();
  const now = art.getBoundingClientRect();
  if (!cover?.width || !painted?.width || !box.width || !now.width || !art.offsetWidth || !art.offsetHeight)
    return null;
  // Each edge as a share of its cover, the 3D one's and the flying one's, which are the same box on screen.
  const scaleX = painted.width / cover.width / (now.width / box.width);
  const scaleY = painted.height / cover.height / (now.height / box.height);
  const x = box.left + ((painted.left - cover.left) / cover.width) * box.width - now.left;
  const y = box.top + ((painted.top - cover.top) / cover.height) * box.height - now.top;
  // In the art's own pixels: the flying cover is scaled.
  const local = { x: now.width / art.offsetWidth, y: now.height / art.offsetHeight };
  return `translate(${x / local.x}px, ${y / local.y}px) scale(${scaleX}, ${scaleY})`;
}
