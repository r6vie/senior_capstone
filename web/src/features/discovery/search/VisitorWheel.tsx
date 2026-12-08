import { type CSSProperties, useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { artFor } from "../../../ui/art/bookArt";
import type { ExpressionName } from "../../../ui/rig";
import { reducedMotion } from "../../interview/librarian/pen";
import type { BookCard } from "../BookReader";
import { BOOK_RATIO, type Place } from "./hand";
import { spring } from "./motion";
import { type Approach, Specs, type Spot } from "./Specs";
import { Stage, type StagedBook } from "./Stage";
import { sides, stepOf, WHEEL_SIZE, wheelPlace } from "./wheel";
import "./WheelSearch.css";
import "./VisitorWheel.css";

// Search for a visitor, the Librarian browses (docs/design/system.md, "Build handoff: search for a visitor"; board
// SearchVisitorA, approved by Josef 2026-12-08). Member search's opening, unchanged (the books rise into the wheel,
// middle first), then the line and the red Join, and a Librarian that reads its way along the wheel while it waits:
// every 4s it glides to the next book, which lifts out of the fan while the floor takes its cover's colour. The first
// key, or a hover on Join, stops it with a Nod. A visitor never asks the Librarian and never runs a search: the wheel
// is the shelf as it is.

const LINE = "Join, then tell me what you’re trying to figure out.";

// Member search's opening (round 2, 1), kept as it is.
const OPEN_RISE_MS = 600;
const OPEN_APART = 40;
const AFTER_LANDING = 200;
// Then the line (240ms), Join 200ms after it, and the spectacles once Join is up.
const JOIN_AFTER = 200;
const POP_AFTER = 240;
/** Hello's own length (ui/rig: it ends at 2.0s), before the spectacles start reading. */
const HELLO_MS = 2000;
const BROWSE_EVERY = 4000;
const GLIDE_MS = 900;
const LEAN = 8;
const LIFT_MS = 240;

type Geometry = {
  W: number;
  header: number;
  ink: number;
  lift: number;
  reach: number;
  specsW: number;
  above: number;
  /** Join's foot on the page: desktop top 274, 52 high; phone top 380, 48 high. */
  joinFoot: number;
};
// Desktop: 150 wide, about y 364 over a 900 window, so 133 over the front book's top; phone 100 wide, about y 470,
// 141 over it. The range: two books each side of the middle, or on a phone the three in full view.
const DESK: Geometry = {
  W: 300,
  header: 80,
  ink: 0.48,
  lift: 96,
  reach: 2,
  specsW: 150,
  above: 133,
  joinFoot: 326,
};
const PHONE: Geometry = {
  W: 196,
  header: 56,
  ink: 0.4,
  lift: 64,
  reach: 1,
  specsW: 100,
  above: 141,
  joinFoot: 428,
};

type Keyed = { card: BookCard; key: string };
type Look = { motion?: string; delay?: number; enterMs?: number; from?: Place };

/** Out and back along the wheel: 0, 1, 2, 1, 0, -1, -2, -1, 0, … for a reach of 2. */
export function browseStep(index: number, reach: number): number {
  if (reach <= 0) return 0;
  const period = 4 * reach;
  const at = ((index % period) + period) % period;
  if (at <= reach) return at;
  if (at <= 3 * reach) return 2 * reach - at;
  return at - 4 * reach;
}

export function VisitorWheel({
  catalog,
  phone = false,
  keyboard = 0,
  typed,
  onJoin,
}: {
  catalog: BookCard[];
  phone?: boolean;
  /** How far a phone's on-screen keyboard covers the bottom of the window. */
  keyboard?: number;
  /** Something has been typed in the field: the browse stops. */
  typed: boolean;
  onJoin: () => void;
}) {
  const geo = phone ? PHONE : DESK;
  const { W, header: HEADER } = geo;
  const H2 = W * BOOK_RATIO;
  const layer = useRef<HTMLDivElement>(null);
  const [size, setSize] = useState({ width: 0, height: 0 });
  const [wheel, setWheel] = useState<Keyed[]>([]);
  const [looks, setLooks] = useState<Map<string, Look>>(new Map());
  const [line, setLine] = useState(false);
  const [join, setJoin] = useState(false);
  const [reading, setReading] = useState<number | null>(null);
  const [colour, setColour] = useState<string | null>(null);
  const [spot, setSpot] = useState<Spot>({ kind: "hidden" });
  const [approach, setApproach] = useState<Approach>({ kind: "move" });
  const [tilt, setTilt] = useState(0);
  const [expression, setExpression] = useState<{ name: ExpressionName; then?: ExpressionName }>({
    name: "listen",
  });
  const play = useCallback(
    (name: ExpressionName, then?: ExpressionName) => setExpression({ name, then }),
    [],
  );
  const stopped = useRef(false);
  const popped = useRef(false);
  const at_ = useRef(0);

  // Two timelines: the opening (the line, Join, the pop), which a key never cuts short, and the browse, which it ends.
  const opening = useRef<ReturnType<typeof setTimeout>[]>([]);
  const browsing = useRef<ReturnType<typeof setTimeout>[]>([]);
  useEffect(
    () => () => {
      for (const timer of [...opening.current, ...browsing.current]) clearTimeout(timer);
    },
    [],
  );

  useLayoutEffect(() => {
    const element = layer.current;
    if (!element) return;
    // A DOM without layout (a test's) reads it from the window.
    const measure = () =>
      setSize({
        width: element.clientWidth || window.innerWidth,
        height: element.clientHeight || Math.max(0, window.innerHeight - HEADER),
      });
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(element);
    return () => observer.disconnect();
  }, [HEADER]);

  const bookTop = HEADER + size.height - 0.92 * H2;
  /** Over the book `step` places along the wheel, at the browse's height. */
  const over = useCallback(
    (step: number): Spot => {
      const place = wheelPlace(step, W);
      const x = size.width / 2 + Math.sin((place.angle * Math.PI) / 180) * place.pivot;
      const half = geo.specsW / 2;
      return {
        kind: "point",
        x: Math.max(12 + half, Math.min(size.width - 12 - half, x)),
        // On a short window, never over Join: 16px under it at least, over the books' tops instead.
        y: Math.max(bookTop - geo.above, geo.joinFoot + 16),
        w: geo.specsW,
      };
    },
    [W, size.width, bookTop, geo],
  );
  const overRef = useRef(over);
  overRef.current = over;
  /** The book they are over, so a resize keeps them over it. */
  const here = useRef(0);
  // biome-ignore lint/correctness/useExhaustiveDependencies: only when the window's size moves the wheel
  useEffect(() => {
    if (popped.current) setSpot(over(here.current));
  }, [size.width, size.height]);

  /** Reads the book `step` places along: it lifts out of the fan and the floor takes its cover's colour. */
  const read = useCallback(
    (step: number) => {
      const card = wheel[stepIndex(step, wheel.length)]?.card;
      setReading(step);
      setColour(card ? artFor(card.id, card.design).halo : null);
      setTilt(0);
      play("read");
    },
    [wheel, play],
  );
  const readRef = useRef(read);
  readRef.current = read;
  const count = useRef(0);
  count.current = wheel.length;

  const browse = useCallback(() => {
    if (stopped.current) return;
    at_.current += 1;
    // Never past the books there are: a small shelf reads only the places it fills on both sides.
    const { left, right } = sides(count.current);
    const reach = Math.min(geo.reach, left, right);
    const from = browseStep(at_.current - 1, reach);
    const to = browseStep(at_.current, reach);
    // The book just read sinks back as they move on; they lean toward the next.
    setReading(null);
    setTilt(Math.sign(to - from) * LEAN);
    setApproach({ kind: "move", ms: GLIDE_MS });
    here.current = to;
    setSpot(overRef.current(to));
    browsing.current.push(
      setTimeout(() => {
        if (stopped.current) return;
        readRef.current(to);
        browsing.current.push(setTimeout(browse, BROWSE_EVERY - GLIDE_MS));
      }, GLIDE_MS),
    );
  }, [geo.reach]);

  // ---------- Search opens: the books rise into the wheel, then the line, Join and the Librarian ----------
  const opened = useRef(false);
  // biome-ignore lint/correctness/useExhaustiveDependencies: once, when the shelf is there to deal from
  useEffect(() => {
    if (opened.current || !catalog.length || !size.width) return;
    opened.current = true;
    const first = catalog.slice(0, WHEEL_SIZE);
    const look = new Map<string, Look>();
    const list = first.map((card, rank) => {
      const key = `${card.id}~open`;
      const step = stepOf(rank, first.length);
      const place = wheelPlace(step, W);
      look.set(key, {
        enterMs: OPEN_RISE_MS,
        delay: Math.abs(step) * OPEN_APART,
        from: { ...place, drop: place.drop + H2 * place.scale * 1.05 },
      });
      return { card, key };
    });
    setLooks(look);
    setWheel(list);
    const landed = OPEN_RISE_MS + sides(first.length).right * OPEN_APART + AFTER_LANDING;
    const later = (ms: number, run: () => void) => opening.current.push(setTimeout(run, ms));
    later(landed, () => setLine(true));
    later(landed + JOIN_AFTER, () => setJoin(true));
    later(landed + JOIN_AFTER + POP_AFTER, () => {
      popped.current = true;
      const still = reducedMotion();
      // Up from behind the middle book.
      setApproach({ kind: "pop", edge: HEADER + size.height - 0.92 * H2 });
      setSpot(overRef.current(0));
      // Reduced motion: no drift and no lift; they stay at the hello place, listening.
      if (still) {
        play("listen");
        return;
      }
      if (stopped.current) {
        play("nod", "listen");
        return;
      }
      play("hello", "listen");
      browsing.current.push(
        setTimeout(() => {
          if (stopped.current) return;
          readRef.current(0);
          browsing.current.push(setTimeout(browse, BROWSE_EVERY));
        }, HELLO_MS),
      );
    });
  }, [catalog.length, size.width]);

  /** The first key, or a hover on Join: the browse stops, and the spectacles turn to the field and nod once. */
  const stop = useCallback(() => {
    if (stopped.current) return;
    stopped.current = true;
    for (const timer of browsing.current) clearTimeout(timer);
    browsing.current = [];
    setReading(null);
    setColour(null);
    setTilt(0);
    if (!popped.current) return;
    if (!reducedMotion()) {
      here.current = 0;
      setApproach({ kind: "move" });
      setSpot(overRef.current(0));
    }
    play("nod", "listen");
  }, [play]);
  useEffect(() => {
    if (typed) stop();
  }, [typed, stop]);

  const still = reducedMotion();
  const staged: StagedBook[] = wheel.map((book, rank) => {
    const step = stepOf(rank, wheel.length);
    let place = wheelPlace(step, W);
    const lifted = !still && reading === step;
    if (lifted) place = { ...place, y: place.y - geo.lift };
    const look = looks.get(book.key) ?? {};
    // Once the opening has risen, a book lifts and sinks on the spring.
    const settled = reading !== null || popped.current;
    return {
      card: book.card,
      key: book.key,
      place,
      ...look,
      ...(settled
        ? { enterMs: undefined, delay: 0, motion: `transform ${LIFT_MS}ms ${spring(LIFT_MS)}` }
        : {}),
    };
  });

  const inkTop = size.height - geo.ink * (size.height + HEADER);
  const node = (
    <div
      className="sw-layer sv-layer"
      ref={layer}
      data-phone={phone || undefined}
      data-keyboard={(phone && keyboard > 0) || undefined}
      style={{ "--floor-ms": "600ms", ...(colour ? { "--halo": colour } : {}) } as CSSProperties}
    >
      <div className="sw-page" style={{ height: `${size.height}px` }}>
        <div
          className="sw-floor sw-floor-ink"
          data-on={!colour || undefined}
          style={{ top: `${inkTop}px` }}
        />
        <div
          className="sw-floor sv-floor-colour"
          data-on={Boolean(colour) || undefined}
          style={{ top: `${inkTop}px` }}
        />
        {line && <p className="sv-say">{LINE}</p>}
        {join && (
          <button
            type="button"
            className="button button-primary sv-join"
            onClick={onJoin}
            onPointerEnter={stop}
          >
            Join
          </button>
        )}
        <section className="sw-books" aria-label="Books">
          <Stage books={staged} width={W} label="Books" />
        </section>
      </div>
    </div>
  );

  return (
    <>
      {createPortal(node, document.body)}
      <Specs
        spot={spot}
        approach={approach}
        expression={expression.name}
        then={expression.then}
        tilt={tilt}
      />
    </>
  );
}

/** The rank standing `step` places along a wheel of `n` books (the inverse of stepOf). */
function stepIndex(step: number, n: number): number {
  return step >= 0 ? step : n + step;
}
