import { type CSSProperties, forwardRef, useLayoutEffect, useRef, useState } from "react";
import { ArtImage } from "../../../ui/art/ArtImage";
import { artFor, coverInk } from "../../../ui/art/bookArt";
import { reducedMotion } from "../../interview/librarian/pen";
import type { BookCard } from "../BookReader";
import { TRAVEL } from "./Stage";
import "../../book/studio/Book3D.css";
import { BookRibbon } from "../BookmarkButton";
import { useBookmarked } from "../bookmarks";
import "./HeroBook.css";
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
/** Turning to face the reader and back: the other books' hover timings (styles.css, .book-rise: in on risen's, out
 *  on rest's), a turn of the whole rest yaw taking the in time. */
const TURN_IN_MS = 380;
const TURN_IN_EASE = "cubic-bezier(0.45, 0.05, 0.25, 1)";
const TURN_OUT_MS = 300;
const TURN_OUT_EASE = "cubic-bezier(0.45, 0, 0.55, 1)";

/** Flat (risen, turning to rest), from the side (stepping), or simply there at rest (the shelf's recommended book). */
/** `fly`: a flat book is still travelling to this place when the 3D one takes over (search's pick rising): it
 *  carries on from where that book is now, along the same curve, and turns as it comes (Josef 2026-12-09). */
export type HeroArrival =
  | {
      kind: "flat";
      /** `from`: the flat book's centre, width and tilt when measured; `ms` is what was
       *  left of the rise then. `at` is the document timeline's time of the frame it was measured in. */
      fly?: { from: { x: number; y: number; width: number; angle: number }; ms: number; at: number };
    }
  | { kind: "side"; from: 1 | -1 }
  | { kind: "still" };
/** The rise's one curve, an ease-out with no overshoot. Its tail from any point is the same curve, so a book that
 *  takes over part-way along it carries on at the same speed. */
export const RISE_EASE = "cubic-bezier(0.33, 1, 0.68, 1)";
/** Turning while it travels: from still, so the angle starts easing in under the move, and settling with it. */
const FLY_TURN_EASE = "cubic-bezier(0.4, 0, 0.2, 1)";

const FACING = "rotateY(0deg) rotateX(0deg)";

/** Opening: the book turns square to the screen so the book screen's flight starts from a flat cover, as it does from
 *  any book, and is held so until the book closes. A pointer has usually turned it already (hover, HeroBook.css): then
 *  it is only held; else (touch, keys) it turns now, over the part of the turn left. Null where nothing turns (reduced
 *  motion, no Web Animations). */
export function settleFlat(front: Element | null): Animation | null {
  const turn = front?.closest<HTMLElement>(".b3-book");
  if (!turn || reducedMotion() || typeof turn.animate !== "function") return null;
  const from = getComputedStyle(turn).transform;
  const left = yawOf(from) / REST_YAW;
  return turn.animate([{ transform: from }, { transform: FACING }], {
    duration: left < 0.02 ? 0 : Math.max(160, TURN_IN_MS * Math.min(1, left)),
    easing: TURN_IN_EASE,
    fill: "forwards",
  });
}

/** Closed again: the held book eases from facing the reader to where it is drawn now (its rest, or still facing if
 *  the pointer is on it). */
export function unsettle(flat: Animation | null) {
  if (!flat) return;
  const turn = flat.effect instanceof KeyframeEffect ? flat.effect.target : null;
  flat.cancel();
  if (!(turn instanceof HTMLElement) || reducedMotion()) return;
  const to = getComputedStyle(turn).transform;
  if (yawOf(to) < 0.5) return;
  turn.animate([{ transform: FACING }, { transform: to }], { duration: TURN_OUT_MS, easing: TURN_OUT_EASE });
}

/** How far a drawn transform is turned about the vertical, in degrees. */
function yawOf(transform: string): number {
  if (!transform || transform === "none" || typeof DOMMatrix === "undefined") return 0;
  const m = new DOMMatrix(transform);
  return (Math.acos(Math.max(-1, Math.min(1, m.m11))) * 180) / Math.PI;
}

export const HeroBook = forwardRef<
  HTMLDivElement,
  {
    card: BookCard;
    width?: number;
    arrival: HeroArrival;
    yaw?: number;
    style?: CSSProperties;
    /** It opens on a click: it turns to face the pointer on hover (HeroBook.css). */
    onOpen?: () => void;
    /** The book that was up, sliding down out of its place and dissolving as another turns in (HeroBook.css). */
    leaving?: boolean;
    /** Waits this long before it fades in and turns: a swap's leaving book is gone first (ms). */
    after?: number;
  }
>(function HeroBook(
  { card, width = HERO_W, arrival, yaw: rest = REST_YAW, style, onOpen, leaving, after = 0 },
  front,
) {
  const turn = useRef<HTMLDivElement>(null);
  const move = useRef<HTMLDivElement>(null);
  const root = useRef<HTMLDivElement>(null);
  const art = artFor(card.id, card.design);
  const bookmarked = useBookmarked(card.id);
  const start = arrival.kind === "flat" ? 0 : arrival.kind === "side" ? rest + 14 * arrival.from : rest;
  // Kept from its mount: the swap that set it is over a render later (its leaving book is "back"), and a wait taken
  // away part-way showed the new book at once, over the old one.
  const [waits] = useState(() => after > 0 && !reducedMotion());
  const [waitMs] = useState(after);

  // Mounted at its start, then eased to rest; a new book is a new element (keyed by its caller).
  // biome-ignore lint/correctness/useExhaustiveDependencies: plays once, as it arrives
  useLayoutEffect(() => {
    const node = turn.current;
    if (!node || arrival.kind === "still" || typeof node.animate !== "function" || reducedMotion()) return;
    const tilt = (yaw: number) => `rotateY(${yaw}deg) rotateX(${(3 * yaw) / REST_YAW}deg)`;
    const fly = arrival.kind === "flat" ? arrival.fly : undefined;
    const box = root.current?.getBoundingClientRect();
    if (fly && box?.width && move.current) {
      // Its flat front, before the turn: the box a hair closer for the book's depth (WheelSearch's heroFlat).
      const depth = (44 * width) / B3_W / 2;
      const near = 1700 / (1700 - depth);
      const scale = fly.from.width / (box.width * near);
      const dx = fly.from.x - (box.left + box.width / 2);
      const dy = fly.from.y - (box.top + box.height / 2);
      const carry = move.current.animate(
        [
          { transform: `translate(${dx}px, ${dy}px) rotate(${fly.from.angle}deg) scale(${scale})` },
          { transform: "none" },
        ],
        { duration: fly.ms, easing: RISE_EASE },
      );
      // Started at the frame the flat book was measured in, not this one, so it is exactly where that book would be.
      carry.startTime = fly.at;
    }
    const turning = node.animate([{ transform: tilt(start) }, { transform: tilt(rest) }], {
      duration: fly ? fly.ms : arrival.kind === "flat" ? LAND_MS : STEP_MS,
      easing: fly ? FLY_TURN_EASE : arrival.kind === "flat" ? "cubic-bezier(0.3, 0, 0.2, 1)" : TRAVEL,
      delay: waits ? waitMs : 0,
      fill: "backwards",
    });
    if (fly && box?.width) turning.startTime = fly.at;
  }, []);

  return (
    <div
      ref={root}
      className="b3 sh-hero-book"
      style={
        {
          ...style,
          "--k": width / B3_W,
          "--halo": art.halo,
          "--b3-rest": `rotateY(${rest}deg) rotateX(${(3 * rest) / REST_YAW}deg)`,
          ...(waits ? { "--hero-after": `${waitMs}ms` } : {}),
        } as CSSProperties
      }
      data-turn={onOpen ? "" : undefined}
      data-leaving={leaving || undefined}
      data-after={waits || undefined}
      onClick={onOpen}
      aria-hidden="true"
    >
      <div ref={move} className="b3-move">
        <div className="b3-scene">
          <div ref={turn} className="b3-book">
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
                {bookmarked && <BookRibbon />}
              </span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
});
