// The Librarian's spectacles as a spring rig, run live. A port of the board's rig.py: the same numbers, the same
// geometry and the same path strings, but stepped every animation frame instead of baked into SMIL.
//
// Two lenses (a rounded frame with a hole) and a bridge. Springs carry each channel toward its target; a lens can
// squash, close to a bar and bend into an arc; the bridge is a thick curve whose middle is its own soft spring, so
// it bends and wobbles behind the lenses.

import {
  type Channel,
  EX,
  type ExpressionName,
  type Key,
  listenTracks,
  nextBlink,
  ONCE,
  OP,
  OVER,
  type Tracks,
} from "./expressions";

const KAP = 0.5523;
const W = 47;
const H = 40;
const R = 13; // a lens
const HW = 23;
const HH = 17;
const HR = 4; // its hole
const LC: Pt = [23.5, 20]; // left lens centre in the glyph
const RC: Pt = [80.5, 20]; // right lens centre
const PIV: Pt = [52, 20]; // what the mark rotates around
const FOOT: Pt = [52, 40]; // what it squashes onto
const BR_W = 11; // bridge thickness
export const FPS = 60;
export const SUB = 4;
// The board's lag of the right lens: two frames at its 60fps.
const LAG_SECONDS = 2 / FPS;

type Pt = [number, number];

/** A damped spring: k stiffness, z damping ratio. Mass 1. */
export class Spring {
  x: number;
  v = 0;
  k: number;
  z: number;

  constructor(x = 0, k = 420, z = 0.6) {
    this.x = x;
    this.k = k;
    this.z = z;
  }

  step(target: number, dt: number): number {
    const c = 2 * this.z * Math.sqrt(this.k);
    const a = this.k * (target - this.x) - c * this.v;
    this.v += a * dt;
    this.x += this.v * dt;
    return this.x;
  }
}

// channel: [rest value, stiffness, damping]. Snappy for lids, softer for the head, softest for the bridge.
export const CH: Record<Channel, [number, number, number]> = {
  x: [0, 260, 0.55],
  y: [0, 300, 0.5],
  rot: [0, 240, 0.5],
  sq: [0, 520, 0.42],
  Lx: [0, 380, 0.55],
  Ly: [0, 380, 0.5],
  Lrot: [0, 380, 0.5],
  Lo: [1, 1400, 0.62],
  Lb: [0, 900, 0.55],
  Ld: [0, 900, 0.9],
  Rx: [0, 380, 0.55],
  Ry: [0, 380, 0.5],
  Rrot: [0, 380, 0.5],
  Ro: [1, 1400, 0.62],
  Rb: [0, 900, 0.55],
  Rd: [0, 900, 0.9],
  bb: [0, 520, 0.5],
};
export const CHANNELS = Object.keys(CH) as Channel[];

/** The target at time t. A 'ramp' key is reached linearly from the one before; a step key (the default) changes
 * the target at its moment. */
export function track(keys: Key[], t: number): number {
  let val = keys[0]?.[1] ?? 0;
  let prev: Key | undefined;
  for (const key of keys) {
    const [tk, v, mode = "step"] = key;
    if (t < tk) {
      if (mode === "ramp" && prev) {
        const [t0, v0] = prev;
        return v0 + ((v - v0) * (t - t0)) / (tk - t0);
      }
      return val;
    }
    val = v;
    prev = key;
  }
  return val;
}

/** Linear between [time, value] keys, like SMIL's default calcMode. */
function interpolate(keys: [number, number][], t: number): number {
  let prev: [number, number] | undefined;
  for (const [t1, v1] of keys) {
    if (t < t1) {
      if (!prev) return v1;
      const [t0, v0] = prev;
      return v0 + ((v1 - v0) * (t - t0)) / (t1 - t0);
    }
    prev = [t1, v1];
  }
  return prev?.[1] ?? 1;
}

type Seg = [Pt, Pt, Pt];
type Sub = { start: Pt; segs: Seg[] };

/** A rounded rectangle as 10 cubic segments from the top middle, clockwise; top and bottom edges in halves so they
 * bend. A fixed segment count keeps every frame's path the same shape, so the numbers can be compared frame to frame. */
function rrect(cx: number, cy: number, w: number, h: number, r0: number): Sub {
  const r = Math.max(0, Math.min(r0, w / 2, h / 2));
  const x0 = cx - w / 2;
  const x1 = cx + w / 2;
  const y0 = cy - h / 2;
  const y1 = cy + h / 2;
  const k = r * KAP;
  const segs: Seg[] = [];
  const line = (a: Pt, b: Pt) =>
    segs.push([
      [(2 * a[0] + b[0]) / 3, (2 * a[1] + b[1]) / 3],
      [(a[0] + 2 * b[0]) / 3, (a[1] + 2 * b[1]) / 3],
      b,
    ]);
  line([cx, y0], [x1 - r, y0]);
  segs.push([
    [x1 - r + k, y0],
    [x1, y0 + r - k],
    [x1, y0 + r],
  ]);
  line([x1, y0 + r], [x1, y1 - r]);
  segs.push([
    [x1, y1 - r + k],
    [x1 - r + k, y1],
    [x1 - r, y1],
  ]);
  line([x1 - r, y1], [cx, y1]);
  line([cx, y1], [x0 + r, y1]);
  segs.push([
    [x0 + r - k, y1],
    [x0, y1 - r + k],
    [x0, y1 - r],
  ]);
  line([x0, y1 - r], [x0, y0 + r]);
  segs.push([
    [x0, y0 + r - k],
    [x0 + r - k, y0],
    [x0 + r, y0],
  ]);
  line([x0 + r, y0], [cx, y0]);
  return { start: [cx, y0], segs };
}

/** A lens in its own space (centre 0,0). o: 1 open, 0 closed to a bar, above 1 wider. */
export function lensGeo(o: number, bend: number, drop: number) {
  const grow = Math.max(0, o - 1);
  const oc = Math.min(1, Math.max(0, o));
  const h = 14 + (H - 14) * oc;
  const w = W * (0.88 + 0.12 * oc); // a closed lens is a solid, chunky lid, as heavy as the mark
  // drop 1: the lid comes down from the top and the bottom stays. drop 0: it closes toward the bridge's line, so a
  // closed lens and the bridge meet level
  const cy = (drop * (H - h)) / 2 + (1 - drop) * -5 * (1 - oc);
  const hh = HH * Math.max(0, (oc - 0.3) / 0.7);
  const hw = HW * (0.82 + 0.18 * oc) * Math.min(1, hh / 3); // the hole shrinks to a point, so no hairline is left
  const sx = 1 + grow * 0.2;
  const sy = 1 + grow; // wide eyes grow mostly taller, so the lenses don't collide
  const out = rrect(0, cy, w, h, Math.min(R, h / 2));
  const hole = rrect(0, cy, hw, Math.max(hh, 0.0001), Math.min(HR, hh / 2));
  const deform = ([x, y0]: Pt): Pt => {
    const y = y0 + bend * (1 - (x / (w / 2)) ** 2);
    return [x * sx, y * sy];
  };
  // Inside the frame, so the bridge's cut end never shows; a blink doesn't move it, a lid lowered from the top does.
  // 8.5: half the bridge plus the lid's rounded corner.
  const anchor = (side: number): Pt =>
    deform([side * w * 0.36, drop * Math.max(-6.5, cy - h / 2 + 8.5) + (1 - drop) * -6.5]);
  return { out, hole, deform, anchor, h };
}

/** One frame's channel values, plus the head's vertical speed (the stretch reads it). */
export type Pose = Record<Channel, number> & { vy: number };

export function restPose(): Pose {
  const st = { vy: 0 } as Pose;
  for (const c of CHANNELS) st[c] = CH[c][0];
  return st;
}

/** The world transform for one lens: its own offset and rotation, then the whole mark's squash, rotation and move. */
function mk(st: Pose, side: number, lag?: Pose): (p: Pt) => Pt {
  const L = side < 0;
  let g: Pose = st;
  if (lag) {
    // the lens a beat behind, but only a little: a fast fall must not shear it
    g = { ...lag };
    g.x = st.x + Math.max(-3, Math.min(3, lag.x - st.x));
    g.y = st.y + Math.max(-3, Math.min(3, lag.y - st.y));
  }
  const c = L ? LC : RC;
  const ox = L ? st.Lx : st.Rx;
  const oy = L ? st.Ly : st.Ry;
  const lr = ((L ? st.Lrot : st.Rrot) * Math.PI) / 180;
  const gr = (g.rot * Math.PI) / 180;
  const sq = g.sq - Math.min(0.1, Math.abs(g.vy) * 0.0007); // stretch along fast vertical moves
  const sx = 1 + sq;
  const sy = 1 / (1 + sq);
  const cl = Math.cos(lr);
  const sl = Math.sin(lr);
  const cg = Math.cos(gr);
  const sg = Math.sin(gr);
  return ([px, py]) => {
    let x = px * cl - py * sl;
    let y = px * sl + py * cl;
    x += c[0] + ox;
    y += c[1] + oy;
    x = FOOT[0] + (x - FOOT[0]) * sx;
    y = FOOT[1] + (y - FOOT[1]) * sy;
    const dx = x - PIV[0];
    const dy = y - PIV[1];
    return [PIV[0] + dx * cg - dy * sg + g.x, PIV[1] + dx * sg + dy * cg + g.y];
  };
}

/** Python's f'{v:.1f}' with trailing zeros dropped, so the strings match the board's byte for byte. */
function f(v: number): string {
  // An exact tie (12.25) rounds to even in Python and away from zero in toFixed.
  const tenths = v * 10;
  const tie = Math.abs(tenths % 1) === 0.5;
  const s = tie ? ((2 * Math.round(tenths / 2)) / 10).toFixed(1) : v.toFixed(1);
  if (s === "0.0" || s === "-0.0") return "0";
  return s.endsWith(".0") ? s.slice(0, -2) : s;
}

function pathOf(sub: Sub, fn: (p: Pt) => Pt): string {
  const a = fn(sub.start);
  let d = `M${f(a[0])} ${f(a[1])}`;
  for (const [c1, c2, b] of sub.segs) {
    const p1 = fn(c1);
    const p2 = fn(c2);
    const p3 = fn(b);
    d += `C${f(p1[0])} ${f(p1[1])} ${f(p2[0])} ${f(p2[1])} ${f(p3[0])} ${f(p3[1])}`;
  }
  return `${d}Z`;
}

export type RigPaths = { left: string; right: string; bridge: string; bridgeWidth: number };

type Lens = { out: Sub; hole: Sub; fn: (p: Pt) => Pt; anchor: Pt; h: number };
type Parts = { l: Lens; r: Lens; a: Pt; b: Pt; bw: number };

function placeLens(st: Pose, side: number, lag?: Pose): Lens {
  const L = side < 0;
  const geo = lensGeo(L ? st.Lo : st.Ro, L ? st.Lb : st.Rb, L ? st.Ld : st.Rd);
  const T = mk(st, side, lag);
  // each lens's bridge end is on its inner side
  return {
    out: geo.out,
    hole: geo.hole,
    fn: (q) => T(geo.deform(q)),
    anchor: T(geo.anchor(-side)),
    h: geo.h,
  };
}

function parts(st: Pose, lag: Pose): Parts {
  const l = placeLens(st, -1);
  const r = placeLens(st, 1, lag);
  const bw = BR_W * Math.max(0.82, Math.min(1, Math.min(l.h, r.h) / 18));
  return { l, r, a: l.anchor, b: r.anchor, bw };
}

function draw(p: Parts, mid: Pt): RigPaths {
  const [[ax, ay], [bx, by]] = [p.a, p.b];
  const qx = 2 * mid[0] - (ax + bx) / 2;
  const qy = 2 * mid[1] - (ay + by) / 2;
  const { l, r } = p;
  return {
    left: pathOf(l.out, l.fn) + pathOf(l.hole, l.fn),
    right: pathOf(r.out, r.fn) + pathOf(r.hole, r.fn),
    bridge: `M${f(ax)} ${f(ay)}Q${f(qx)} ${f(qy)} ${f(bx)} ${f(by)}`,
    bridgeWidth: Number(f(p.bw)),
  };
}

/** Where the bridge's middle is headed, and the band it may sit in: a little sag, never a bulge, never a kink (a bulge
 * pokes over a lowered lid). */
function bridgeTarget(p: Parts, bb: number) {
  const cy = (p.a[1] + p.b[1]) / 2;
  return { tx: (p.a[0] + p.b[0]) / 2, ty: cy + bb, lo: cy - 0.5, hi: cy + 3.5 };
}

/** The lowest point of one cubic's y, from its ends and where its slope is zero. */
function cubicLowest(y0: number, y1: number, y2: number, y3: number): number {
  let y = Math.max(y0, y3);
  // y'(t)/3 = a t² + b t + c
  const a = -y0 + 3 * y1 - 3 * y2 + y3;
  const b = 2 * (y0 - 2 * y1 + y2);
  const c = y1 - y0;
  const at = (t: number) => {
    if (t > 0 && t < 1) {
      const u = 1 - t;
      y = Math.max(y, u * u * u * y0 + 3 * u * u * t * y1 + 3 * u * t * t * y2 + t * t * t * y3);
    }
  };
  if (Math.abs(a) < 1e-9) {
    if (Math.abs(b) > 1e-9) at(-c / b);
  } else {
    const d = b * b - 4 * a * c;
    if (d >= 0) {
      at((-b + Math.sqrt(d)) / (2 * a));
      at((-b - Math.sqrt(d)) / (2 * a));
    }
  }
  return y;
}

/** The lowest ink of a lens's outline. */
function lowest(lens: Lens): number {
  let from = lens.fn(lens.out.start)[1];
  let y = from;
  for (const [c1, c2, end] of lens.out.segs) {
    const to = lens.fn(end)[1];
    y = Math.max(y, cubicLowest(from, lens.fn(c1)[1], lens.fn(c2)[1], to));
    from = to;
  }
  return y;
}

/** The mark moved up by `by`. */
function lifted(p: Parts, by: number): Parts {
  const up =
    (fn: (q: Pt) => Pt) =>
    (q: Pt): Pt => {
      const [x, y] = fn(q);
      return [x, y - by];
    };
  return {
    ...p,
    l: { ...p.l, fn: up(p.l.fn) },
    r: { ...p.r, fn: up(p.r.fn) },
    a: [p.a[0], p.a[1] - by],
    b: [p.b[0], p.b[1] - by],
  };
}

/** A still frame: the approved glyph at rest, or with the lids set by o. */
export function stillPaths(o: [number, number] = [1, 1]): RigPaths {
  const st = restPose();
  [st.Lo, st.Ro] = o;
  const p = parts(st, st);
  const t = bridgeTarget(p, st.bb);
  return draw(p, [t.tx, Math.max(t.lo, Math.min(t.hi, t.ty))]);
}

/** The frames' bottom line at rest: with `floor` on, no motion reaches below it. */
const REST_FLOOR = (() => {
  const st = restPose();
  const p = parts(st, st);
  return Math.max(lowest(p.l), lowest(p.r));
})();

type Then = ExpressionName | "hold";

/** The live rig: one spring per channel, the bridge's two middle springs, and a short history for the right lens's
 * lag. play() starts an expression's timeline; step() advances it; paths() draws the current frame. */
export class RigState {
  readonly springs: Record<Channel, Spring>;
  private readonly midX = new Spring(0, CH.bb[1], CH.bb[2]);
  private readonly midY = new Spring(0, CH.bb[1], CH.bb[2]);
  private history: { at: number; pose: Pose }[] = [];
  private clock = 0;
  private random: () => number;

  /** Whether the mark stays at or above its resting bottom line, whatever it plays (something sits just under it). */
  floor = false;
  /** Every expression loops over its whole timeline, a one-shot included (the error pages' calm loops). */
  loopAll = false;
  /** How fast the timeline runs; the springs keep their own time, so a slower pace reads calmer, not sluggish. */
  pace = 1;
  expression: ExpressionName = "listen";
  /** Seconds into the current expression's timeline. */
  t = 0;
  private next: Then = "listen";
  private tracks: Tracks = EX.listen.tracks;
  private loop = 0;
  private blinkAt = 5.2;

  constructor(random: () => number = Math.random) {
    this.random = random;
    this.springs = {} as Record<Channel, Spring>;
    for (const c of CHANNELS) this.springs[c] = new Spring(CH[c][0], CH[c][1], CH[c][2]);
    this.snapBridge();
  }

  /** Restart an expression's timeline at t=0. The springs carry on from where they are: no reset, no snap. */
  play(name: ExpressionName, then?: ExpressionName) {
    this.expression = name;
    this.t = 0;
    this.loop = 0;
    this.setThen(then);
    this.tracks = EX[name].tracks;
    if (name === "listen") this.retimeBlink(null);
    const over = OVER[name] ?? {};
    for (const c of CHANNELS) {
      const [k, z] = over[c] ?? [CH[c][1], CH[c][2]];
      this.springs[c].k = k;
      this.springs[c].z = z;
    }
    if (name === "enter") {
      // The entrance starts hidden (its opacity is 0 at t=0), so it may jump to its first pose: the drop from above
      // needs the head to start up there, which the board got from its loop.
      for (const c of CHANNELS) {
        this.springs[c].x = track(this.tracks[c] ?? [[0, CH[c][0]]], 0);
        this.springs[c].v = 0;
      }
      this.history = [];
      this.snapBridge();
    }
  }

  /** Who follows a one-shot. Curious holds its last pose by default: on the board it holds until the member's first
   * keystroke, and the parent knows when that is. Everything else settles into listening. */
  setThen(then?: ExpressionName) {
    this.next = then ?? (this.expression === "curious" ? "hold" : "listen");
  }

  /** The group's opacity: only the entrance fades in. */
  get opacity(): number {
    const keys = OP[this.expression];
    return keys ? interpolate(keys, this.t) : 1;
  }

  step(dt: number) {
    const n = Math.max(SUB, Math.ceil(dt * FPS * SUB - 1e-9));
    const h = dt / n;
    for (let i = 0; i < n; i++) {
      this.advanceTimeline();
      const def = EX[this.expression];
      const once = this.loopAll ? undefined : ONCE[this.expression];
      const tt = once ? Math.min(this.t, once.end) : this.t % def.T;
      for (const c of CHANNELS) {
        const keys = this.tracks[c];
        this.springs[c].step(keys ? track(keys, tt) : CH[c][0], h);
      }
      this.t += h * this.pace;
    }
    this.clock += dt;
    this.history.push({ at: this.clock, pose: this.pose() });
    // keep only what the lag can still reach back to
    while ((this.history[1]?.at ?? Number.POSITIVE_INFINITY) <= this.clock - LAG_SECONDS)
      this.history.shift();

    const p = parts(this.pose(), this.lagPose());
    const tg = bridgeTarget(p, this.springs.bb.x);
    for (let i = 0; i < n; i++) {
      this.midX.step(tg.tx, h);
      this.midY.step(tg.ty, h);
    }
  }

  /** How far below the resting bottom line the drawn ink reaches now. */
  belowRest(): number {
    const { p } = this.drawn();
    return Math.max(lowest(p.l), lowest(p.r)) - REST_FLOOR;
  }

  paths(): RigPaths {
    const { p, over } = this.drawn();
    const tg = bridgeTarget(p, this.springs.bb.x);
    return draw(p, [this.midX.x, Math.max(tg.lo, Math.min(tg.hi, this.midY.x - over))]);
  }

  /** This frame's parts. With a floor, a tilt or a landing that would dip below the resting bottom line is lifted by
   * the overshoot: the mark pivots on its lowest point, as if standing on the line (the welcome's label sits 2px under
   * it). */
  private drawn(): { p: Parts; over: number } {
    const p = parts(this.pose(), this.lagPose());
    const over = this.floor ? Math.max(0, Math.max(lowest(p.l), lowest(p.r)) - REST_FLOOR) : 0;
    return { p: over > 0 ? lifted(p, over) : p, over };
  }

  pose(): Pose {
    const st = { vy: this.springs.y.v } as Pose;
    for (const c of CHANNELS) st[c] = this.springs[c].x;
    return st;
  }

  /** A one-shot that has run its course hands over; a loop re-rolls listening's blink each time round. */
  private advanceTimeline() {
    const once = this.loopAll ? undefined : ONCE[this.expression];
    if (once) {
      if (this.t >= once.end && this.next !== "hold") this.play(this.next);
      return;
    }
    const loop = Math.floor(this.t / EX[this.expression].T);
    if (loop !== this.loop) {
      this.loop = loop;
      if (this.expression === "listen") this.retimeBlink(this.blinkAt);
    }
  }

  private retimeBlink(prev: number | null) {
    this.blinkAt = nextBlink(prev, this.random);
    this.tracks = listenTracks(this.blinkAt);
  }

  /** The pose two board frames ago, for the right lens's beat behind. */
  private lagPose(): Pose {
    const target = this.clock - LAG_SECONDS;
    let pick = this.history[0]?.pose ?? this.pose();
    for (const h of this.history) if (h.at <= target) pick = h.pose;
    return pick;
  }

  private snapBridge() {
    const p = parts(this.pose(), this.pose());
    const tg = bridgeTarget(p, this.springs.bb.x);
    this.midX.x = tg.tx;
    this.midY.x = tg.ty;
    this.midX.v = 0;
    this.midY.v = 0;
  }
}
