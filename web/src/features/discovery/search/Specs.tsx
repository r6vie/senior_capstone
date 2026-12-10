import { type CSSProperties, type RefObject, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { type ExpressionName, LibrarianRig } from "../../../ui/rig";
import { reducedMotion } from "../../interview/librarian/pen";
import { bezier } from "./glide";
import { TRAVEL } from "./Stage";

// One Librarian (docs/design/system.md, round 2, 4; Josef: "there is one identity of the librarian"): there is only
// ever one pair of spectacles. They never fade out in one place and in at another; they move and scale from place to
// place, a FLIP of this one element, translate plus scale, 420–520ms by distance on the travel curve, with no
// overshoot. Into a mark (the question's, the hero's) they arrive from the left. Reduced motion cross-fades them
// (150ms).

/** Where the spectacles are: hidden, a point on the screen (x is the glyph's centre, y its top, w its width), or the
 *  box of a mark on the page, which they fill. */
export type Spot =
  | { kind: "hidden" }
  | { kind: "point"; x: number; y: number; w: number }
  | { kind: "mark"; mark: RefObject<HTMLElement | null> };

/** How they get there: a straight move (over `ms`, else by distance), in from the left into a mark, or up from behind
 *  a book's top edge. */
/** How they come to a new place. `follow`: the place moved under them (the window changed), so they are simply there. */
export type Approach =
  | { kind: "move"; ms?: number }
  | { kind: "left" }
  | { kind: "pop"; edge: number }
  | { kind: "follow" };

// The rig draws the glyph inside room for its moves: viewBox -16 -14 136 68, the glyph 106 x 40 at (0, 0).
const VIEW_W = 136;
const VIEW_H = 68;
const GLYPH_W = 106;
const PAD_X = 16;
const PAD_Y = 14;

/** `clip`: how much of the glyph's top is hidden, when its mark has scrolled under the header with its page. */
// A clip cuts only the edge it means to: the spectacles draw past their box (the hello's lift, the nod, curious; the
// rig's ROOM), so the other sides of an inset stand well outside it (Josef 2026-12-08: the hello lost its top as
// search opened, cut by the rise's own inset).
const OUTSIDE = "-50%";
const cutTop = (px: number) => `inset(${px}px ${OUTSIDE} ${OUTSIDE} ${OUTSIDE})`;
const cutBottom = (px: number) => `inset(${OUTSIDE} ${OUTSIDE} ${px}px ${OUTSIDE})`;
type Box = { left: number; top: number; width: number; clip?: number };

function boxOf(spot: Spot): Box | null {
  if (spot.kind === "hidden") return null;
  let x: number;
  let y: number;
  let w: number;
  if (spot.kind === "mark") {
    if (!spot.mark.current) return null;
    const rect = spot.mark.current.getBoundingClientRect();
    if (!rect.width) return null;
    w = rect.width;
    x = rect.left + rect.width / 2;
    y = rect.top + (rect.height - (w * 40) / GLYPH_W) / 2;
  } else ({ x, y, w } = spot);
  const width = (w * VIEW_W) / GLYPH_W;
  const unit = width / VIEW_W;
  const top = y - PAD_Y * unit;
  const edge =
    spot.kind === "mark" ? spot.mark.current?.closest(".sw-layer")?.getBoundingClientRect().top : undefined;
  return { left: x - width / 2, top, width, clip: edge !== undefined && edge > top ? edge - top : 0 };
}

/** The window's margin the spectacles keep to on their way somewhere. */
const EDGE = 12;
/** Below this width the search is laid out for a phone (WheelSearch). */
const PHONE_BELOW = 720;

/** The glide into a mark in the words, before its distance adds to it. */
const INK_GLIDE_MS = 640;
/** Its ease: the app's glides' (glide.ts, the search field's), gentle out and slow in. */
const INK_EASING = "cubic-bezier(0.45, 0.05, 0.25, 1)";
const INK_EASE = bezier(0.45, 0.05, 0.25, 1);

/** The spectacles' way into a mark, as keyframes of their offset from it (dx, dy at their start size `scale`): a cubic
 *  curve that leaves level and arrives level from `aside`, sampled finely with its time eased as a whole, so the path
 *  has no corner and the speed no step. */
function curveIn(dx: number, dy: number, scale: number, aside: number, around: boolean): Keyframe[] {
  // Out to the margin at its own height first (a phone), else half way across, then level in from the left.
  const one = around ? { x: aside, y: dy } : { x: (dx + aside) / 2, y: dy };
  const two = { x: aside, y: 0 };
  const at = (t: number, a: number, b: number, c: number, d: number) =>
    (1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * b + 3 * (1 - t) * t * t * c + t ** 3 * d;
  const steps = 40;
  const frames: Keyframe[] = [];
  for (let step = 0; step <= steps; step++) {
    const t = INK_EASE(step / steps);
    const x = at(t, dx, one.x, two.x, 0);
    const y = at(t, dy, one.y, two.y, 0);
    const size = scale + (1 - scale) * t;
    frames.push({ transform: `translate(${x.toFixed(2)}px, ${y.toFixed(2)}px) scale(${size.toFixed(4)})` });
  }
  return frames;
}

export function Specs({
  spot,
  approach = { kind: "move" },
  expression,
  then,
  label,
  measure,
  tilt = 0,
}: {
  spot: Spot;
  approach?: Approach;
  expression: ExpressionName;
  then?: ExpressionName;
  label?: string;
  /** Changes when a mark may have moved on its page without the page itself moving (a step to another book whose
   *  words sit higher): the spectacles measure it again and glide there (QC 2026-12-07, 9ad8b08 must-fix 6). */
  measure?: number;
  /** Leaning, in degrees (a visitor's Librarian leans toward the book it glides to). */
  tilt?: number;
}) {
  const element = useRef<HTMLDivElement>(null);
  const [box, setBox] = useState<Box | null>(null);
  const last = useRef<Box | null>(null);
  // Whether they were at a mark (the field's end, the words' mark), for the way they leave it.
  const wasAtMark = useRef(false);
  const spotKey =
    spot.kind === "hidden"
      ? "hidden"
      : spot.kind === "mark"
        ? spot.mark
        : `${Math.round(spot.x)},${Math.round(spot.y)},${Math.round(spot.w)}`;

  // A new place: the element is put there at once, then played from where it was (FLIP).
  // biome-ignore lint/correctness/useExhaustiveDependencies: moves only when the place itself changes
  useLayoutEffect(() => {
    const next = boxOf(spot);
    const node = element.current;
    // A mark between renders (the hero's words re-keyed as a step swaps them): they stay where they are, and the
    // next place is played from here, so they travel rather than fade in (UI Design 2026-12-08, drift 1).
    if (!next && spot.kind === "mark") return;
    let was = last.current;
    // Caught mid-move: the next move starts from where they are now, never from a jump.
    const running = node?.getAnimations?.() ?? [];
    if (node && was && running.length) {
      const rect = node.getBoundingClientRect();
      was = { left: rect.left, top: rect.top, width: rect.width };
    }
    for (const animation of running) animation.cancel();
    const fromMark = wasAtMark.current;
    wasAtMark.current = spot.kind === "mark";
    last.current = next;
    setBox(next);
    if (!node || !next) return;
    node.style.left = `${next.left}px`;
    node.style.top = `${next.top}px`;
    node.style.width = `${next.width}px`;
    node.style.clipPath = next.clip ? cutTop(next.clip) : "";
    node.style.visibility = "visible";
    // No Web Animations (a test's DOM): the spectacles simply stand in their place.
    if (typeof node.animate !== "function" || approach.kind === "follow") return;
    if (!was) {
      if (approach.kind === "pop" && !reducedMotion()) {
        // Up from behind the book: clipped at its top edge until it clears it.
        const height = (next.width * VIEW_H) / VIEW_W;
        const rise = Math.max(height, approach.edge - next.top);
        const clear = Math.min(1, height / rise);
        node.animate(
          [
            { transform: `translateY(${rise}px)`, clipPath: cutBottom(height) },
            { transform: `translateY(${rise - height}px)`, clipPath: cutBottom(0), offset: clear },
            { transform: "none", clipPath: cutBottom(0) },
          ],
          { duration: 520, easing: TRAVEL },
        );
      } else node.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 150, easing: "ease" });
      return;
    }
    if (reducedMotion()) {
      node.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 150, easing: "ease" });
      return;
    }
    const dx = was.left - next.left;
    const dy = was.top - next.top;
    const scale = was.width / next.width;
    if (Math.abs(dx) < 0.5 && Math.abs(dy) < 0.5 && Math.abs(scale - 1) < 0.01) return;
    const distance = Math.hypot(dx, dy);
    const from = `translate(${dx}px, ${dy}px) scale(${scale})`;
    if (approach.kind === "left") {
      // Into a mark in the words (the line above a book up top), shrinking to its size: one smooth curve that comes in
      // level from the left, eased as a whole (Josef 2026-12-09: it was "too jagged and too fast", two straight legs
      // with a corner at the turn, most of the way in its first third). Just left of the mark, never past the
      // window's 12px margin (UI Design re-check 12-08: on a phone the hero mark sits at x 21).
      const aside = -Math.min(Math.max(64, next.width * 2.2), Math.max(0, next.left - EDGE));
      // On a phone the mark is under the book: from the watching place above it, the pair goes out to the margin at
      // its own height first and comes down beside the cover, never across its top edge.
      const around = window.innerWidth < PHONE_BELOW && dy < -100;
      node.animate(curveIn(dx, dy, scale, aside, around), {
        duration: Math.round(INK_GLIDE_MS + Math.min(180, distance / 4)),
        easing: "linear",
      });
      return;
    }
    // Between a mark and another place (up into the field's end, down from it to the mark by a book's words): the
    // glide into a mark's, slower and eased as one, its size and place in one transform (Josef 2026-12-09: these
    // moves "don't feel polished").
    if (approach.kind === "move" && !approach.ms && (spot.kind === "mark" || fromMark)) {
      node.animate([{ transform: from }, { transform: "none" }], {
        duration: Math.round(INK_GLIDE_MS + Math.min(180, distance / 4)),
        easing: INK_EASING,
      });
      return;
    }
    const duration =
      approach.kind === "move" && approach.ms ? approach.ms : Math.round(420 + Math.min(100, distance / 6));
    node.animate([{ transform: from }, { transform: "none" }], { duration, easing: TRAVEL });
  }, [spotKey, measure]);

  // A mark moves with its page (a resize) or its field (the header's field grows as search opens): the spectacles
  // follow it, at once (UI Design 2026-12-08, drift 2: they were left outside the field after reopening).
  useLayoutEffect(() => {
    if (spot.kind !== "mark") return;
    const follow = () => {
      const next = boxOf(spot);
      if (!next) return;
      last.current = next;
      setBox(next);
      const node = element.current;
      if (node && !node.getAnimations?.().length) {
        node.style.left = `${next.left}px`;
        node.style.top = `${next.top}px`;
        node.style.width = `${next.width}px`;
      }
    };
    let frame = 0;
    // Once the page has laid out again: a resize reaches here before the search lays itself out at the new size
    // (Josef 2026-12-08: with a book up, a resize left them over the book, where the mark had been).
    const later = () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => {
        frame = requestAnimationFrame(follow);
      });
    };
    const resized = () => {
      follow();
      later();
    };
    window.addEventListener("resize", resized);
    document.addEventListener("scroll", follow, true);
    const field = spot.mark.current?.closest(".search");
    const observer = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(resized);
    if (field) observer?.observe(field);
    // The mark and the block it sits in: the words reflow when the window changes, and move the mark.
    const mark = spot.mark.current;
    const block = mark?.closest(".sw-words, .sw-layer");
    if (mark) observer?.observe(mark);
    if (block) observer?.observe(block);
    // The header changing its layout moves the field without resizing it: on a phone the field keeps its width
    // while the avatar steps aside and the row reflows (UI Design re-check 12-08: the dozing pair was left at x 450,
    // off a 390 screen). Any state change in the header is measured again once it has laid out.
    const header = field?.closest("header") ?? field?.parentElement ?? null;
    // Its neighbours' transitions too (the wordmark and the row reflowing), which end in the header, not the field.
    header?.addEventListener("transitionend", follow);
    const changes = typeof MutationObserver === "undefined" ? null : new MutationObserver(later);
    if (header)
      changes?.observe(header, {
        attributes: true,
        subtree: true,
        attributeFilter: ["data-searching", "data-open", "data-dozing", "class"],
      });
    const app = header?.parentElement;
    if (app) changes?.observe(app, { attributes: true, attributeFilter: ["data-searching"] });
    return () => {
      window.removeEventListener("resize", resized);
      document.removeEventListener("scroll", follow, true);
      header?.removeEventListener("transitionend", follow);
      observer?.disconnect();
      changes?.disconnect();
      cancelAnimationFrame(frame);
    };
  }, [spot]);

  const style = {
    left: `${box?.left ?? 0}px`,
    top: `${box?.top ?? 0}px`,
    width: `${box?.width ?? 0}px`,
    visibility: box ? "visible" : "hidden",
    clipPath: box?.clip ? cutTop(box.clip) : undefined,
    "--specs-tilt": `${tilt}deg`,
  } as CSSProperties;
  const node = (
    <div className="sh-specs" ref={element} style={style} data-expression={expression}>
      <LibrarianRig expression={expression} then={then} label={label} />
    </div>
  );
  return typeof document === "undefined" ? null : createPortal(node, document.body);
}

export const SPECS_PAD = { x: PAD_X, y: PAD_Y };
