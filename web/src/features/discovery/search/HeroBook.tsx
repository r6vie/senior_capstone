import { type CSSProperties, forwardRef, useLayoutEffect, useRef } from "react";
import { ArtImage } from "../../../ui/art/ArtImage";
import { artFor, coverInk } from "../../../ui/art/bookArt";
import { reducedMotion } from "../../interview/librarian/pen";
import type { BookCard } from "../BookReader";
import { TRAVEL } from "./Stage";
import "../../book/studio/Book3D.css";
import { CoverTitle } from "../../../ui/CoverTitle";

// The book up top (docs/design/system.md, round 2, 2): the reveal's 3D book, 276 wide, yawed 24°. Its spine is the
// cover's art carried round the edge, with no name and no title band. It has no shadow and no halo: it stands on
// the search floor. It arrives either flat (the risen book, turning to its rest as it lands, 400ms) or already up,
// turned 14° further toward the side it came from (stepping sideways, easing round over 480ms; only the rotation
// moves).

export const HERO_W = 276;
/** The 3D book's own drawing: 340 x 496, scaled by --k. */
const B3_W = 340;
const B3_H = 496;
export const HERO_H = (HERO_W * B3_H) / B3_W;
export const REST_YAW = 24;
const LAND_MS = 400;
const STEP_MS = 480;
const SETTLE_MS = 120;

/** Flat (risen, turning to rest), from the side (stepping), or simply there at rest (the shelf's recommended book). */
export type HeroArrival = { kind: "flat" } | { kind: "side"; from: 1 | -1 } | { kind: "still" };

/** Opening: the book turns square to the screen (120ms) so the book screen's flight starts from a flat cover, as it
 *  does from any book; reverse the animation to turn it back to its rest once the book is closed. Null where nothing
 *  turns (reduced motion, no Web Animations). */
export function settleFlat(front: Element | null): Animation | null {
  const turn = front?.closest<HTMLElement>(".b3-book");
  if (!turn || reducedMotion() || typeof turn.animate !== "function") return null;
  return turn.animate(
    [{ transform: getComputedStyle(turn).transform }, { transform: "rotateY(0deg) rotateX(0deg)" }],
    { duration: SETTLE_MS, easing: "cubic-bezier(0.3, 0, 0.2, 1)", fill: "forwards" },
  );
}

/** Closed again: the settled book turns back to its rest. */
export function unsettle(flat: Animation | null) {
  if (!flat) return;
  flat.reverse();
  flat.finished.then(
    () => flat.cancel(),
    () => undefined,
  );
}

export const HeroBook = forwardRef<
  HTMLDivElement,
  { card: BookCard; width?: number; arrival: HeroArrival; yaw?: number; style?: CSSProperties }
>(function HeroBook({ card, width = HERO_W, arrival, yaw: rest = REST_YAW, style }, front) {
  const turn = useRef<HTMLDivElement>(null);
  const art = artFor(card.id, card.design);
  const start = arrival.kind === "flat" ? 0 : arrival.kind === "side" ? rest + 14 * arrival.from : rest;

  // Mounted at its start, then eased to rest; a new book is a new element (keyed by its caller).
  // biome-ignore lint/correctness/useExhaustiveDependencies: plays once, as it arrives
  useLayoutEffect(() => {
    const node = turn.current;
    if (!node || arrival.kind === "still" || typeof node.animate !== "function" || reducedMotion()) return;
    const tilt = (yaw: number) => `rotateY(${yaw}deg) rotateX(${(3 * yaw) / REST_YAW}deg)`;
    node.animate([{ transform: tilt(start) }, { transform: tilt(rest) }], {
      duration: arrival.kind === "flat" ? LAND_MS : STEP_MS,
      easing: arrival.kind === "flat" ? "cubic-bezier(0.3, 0, 0.2, 1)" : TRAVEL,
    });
  }, []);

  return (
    <div
      className="b3 sh-hero-book"
      style={{ ...style, "--k": width / B3_W, "--halo": art.halo } as CSSProperties}
      aria-hidden="true"
    >
      <div className="b3-move">
        <div className="b3-scene">
          <div
            ref={turn}
            className="b3-book"
            style={{ transform: `rotateY(${rest}deg) rotateX(${(3 * rest) / REST_YAW}deg)` }}
          >
            <span className="b3-face b3-back" />
            <span className="b3-face b3-top" />
            <span className="b3-face b3-edge" />
            <span className="b3-face b3-spine">
              <span className="b3-spine-art" style={{ backgroundImage: `url(${art.cover})` }} />
            </span>
            <div ref={front} className="b3-face b3-front">
              <span className="book">
                <span className="book-cover" style={coverInk(art)}>
                  <ArtImage className="book-art" src={art.cover} />
                  <span className="b3-titles">
                    <CoverTitle title={card.title} />
                  </span>
                  <span className="book-author">{card.author_name}</span>
                </span>
              </span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
});
