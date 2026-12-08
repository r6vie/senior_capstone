// The Librarian's expressions, as spring-rig timelines (a port of the board's motion.py). Times in seconds; each
// key is [time, target, 'ramp'?]. A step key changes the target at that moment and the spring gets there in its own
// time; that is where the overshoot, the settle and the bend come from. Anticipation is written as a small opposite
// key just before.

export type Channel =
  | "x"
  | "y"
  | "rot"
  | "sq"
  | "Lx"
  | "Ly"
  | "Lrot"
  | "Lo"
  | "Lb"
  | "Ld"
  | "Rx"
  | "Ry"
  | "Rrot"
  | "Ro"
  | "Rb"
  | "Rd"
  | "bb";

export type Key = [number, number] | [number, number, "step" | "ramp"];
export type Tracks = Partial<Record<Channel, Key[]>>;

export type ExpressionName =
  | "hello"
  | "listen"
  | "greet"
  | "enter"
  | "write"
  | "watch"
  | "read"
  | "nod"
  | "curious"
  | "wink"
  | "away"
  | "surprise"
  | "rest"
  | "wake"
  | "fetch";

/** A slow float for when the Librarian is still: a sine bob (4s up, 4s down) with a lagging tilt, sampled as ramp keys so the spring
 * only smooths it. Runs from start to T, which should leave a whole number of periods. */
export function drift(start: number, T: number, amp = 2.4, per = 8.0, tilt = 0.7): [Key[], Key[]] {
  const y: Key[] = [[0, 0]];
  const r: Key[] = [[0, 0]];
  if (start > 0) {
    y.push([start, 0]);
    r.push([start, 0]);
  }
  const n = Math.round((T - start) / 0.25);
  for (let i = 1; i <= n; i++) {
    const t = start + i * 0.25;
    const ph = (2 * Math.PI * (t - start)) / per;
    y.push([t, (-amp * (1 - Math.cos(ph))) / 2, "ramp"]);
    r.push([t, tilt * Math.sin(ph), "ramp"]);
  }
  return [y, r];
}

const HELLO_Y: Key[] = [
  [0, 0],
  [0.14, 2.6],
  [0.26, -6],
  [0.62, -1],
  [1.0, 0],
];
const HELLO_ROT: Key[] = [
  [0, 0],
  [0.26, -10],
  [0.6, 8],
  [0.94, 0],
];
const HELLO_REST: Tracks = {
  sq: [
    [0, 0],
    [0.14, 0.1],
    [0.26, -0.03],
    [0.42, 0],
  ],
  x: [
    [0, 0],
    [0.26, -2],
    [0.6, 2],
    [0.94, 0],
  ],
  Ro: [
    [0, 1],
    [1.18, 0],
    [1.44, 1],
  ],
  Rb: [
    [0, 0],
    [1.18, -4],
    [1.44, 0],
  ],
  Rrot: [
    [0, 0],
    [1.18, -6],
    [1.44, 0],
  ],
  Ly: [
    [0, 0],
    [1.18, -1.6],
    [1.44, 0],
  ],
};

/** Listening: still but afloat, a slow bob 4s each way (UI Design, 2026-12-08) and one blink in each 8s loop. The board's blink is at 5.2s; the app
 * moves it each loop (nextBlink) so blinks land 6-10s apart at random. */
export function listenTracks(blinkAt = 5.2): Tracks {
  const [y, rot] = drift(0, 8.0);
  const L = blinkAt;
  const R = blinkAt + 0.03;
  return {
    y,
    rot,
    Lo: [
      [0, 1],
      [L, 0],
      [L + 0.1, 1],
    ],
    Ro: [
      [0, 1],
      [R, 0],
      [R + 0.1, 1],
    ],
    Lb: [
      [0, 0],
      [L, 2],
      [L + 0.1, 0],
    ],
    Rb: [
      [0, 0],
      [R, 2],
      [R + 0.1, 0],
    ],
  };
}

const LISTEN_T = 8.0;
const BLINK_MIN = 0.3;
const BLINK_MAX = LISTEN_T - 0.4; // the blink (and the right lens's 0.03s beat behind) ends inside the loop

/** The next loop's blink time. With one blink per 8s loop, keeping it within 2s of the last one's place puts
 * consecutive blinks 6-10s apart. The first is anywhere in the loop's back half. */
export function nextBlink(prev: number | null, random: () => number): number {
  const lo = prev === null ? 4 : Math.max(BLINK_MIN, prev - 2);
  const hi = prev === null ? BLINK_MAX : Math.min(BLINK_MAX, prev + 2);
  return lo + (hi - lo) * random();
}

const [greetY, greetRot] = drift(1.6, 9.6);
// The entrance floats only 4s before its reset, so its float keeps the 4s period and ends level.
const [enterY, enterRot] = drift(5.2, 9.2, 2.4, 4.0);

export const EX: Record<ExpressionName, { T: number; tracks: Tracks }> = {
  hello: { T: 3.6, tracks: { y: HELLO_Y, rot: HELLO_ROT, ...HELLO_REST } },
  listen: { T: LISTEN_T, tracks: listenTracks() },
  // the welcome: Hello once, then afloat until the member starts
  greet: {
    T: 9.6,
    tracks: { y: [...HELLO_Y, ...greetY.slice(2)], rot: [...HELLO_ROT, ...greetRot.slice(2)], ...HELLO_REST },
  },
  // the entrance: hidden above, it drops in, lands with a squash and a blink, its eyes pop wide, it glances left and
  // right, says Hello, then floats. On the board the loop hides it (opacity) while it resets.
  enter: {
    T: 10.0,
    tracks: {
      y: [
        [0, -90],
        [0.3, 0],
        [2.6, 0],
        [2.74, 2.6],
        [2.86, -6],
        [3.22, -1],
        [3.6, 0],
        ...enterY.slice(2),
        [9.6, 0],
        [9.75, -90],
      ],
      sq: [
        [0, 0],
        [0.62, 0.14],
        [0.8, -0.04],
        [1.0, 0],
        [2.74, 0.1],
        [2.86, -0.03],
        [3.02, 0],
      ],
      rot: [
        [0, 0],
        [0.62, 3],
        [0.9, -1.5],
        [1.2, 0],
        [2.86, -10],
        [3.2, 8],
        [3.54, 0],
        ...enterRot.slice(2),
        [9.6, 0],
      ],
      x: [
        [0, 0],
        [1.45, -5],
        [1.95, 5],
        [2.4, 0],
        [2.86, -2],
        [3.2, 2],
        [3.54, 0],
      ],
      Lx: [
        [0, 0],
        [1.4, -7],
        [1.9, 7],
        [2.4, 0],
      ],
      Rx: [
        [0, 0],
        [1.43, -7],
        [1.93, 7],
        [2.43, 0],
      ],
      Lrot: [
        [0, 0],
        [1.4, -4],
        [1.9, 4],
        [2.4, 0],
      ],
      Rrot: [
        [0, 0],
        [1.43, -4],
        [1.93, 4],
        [2.43, 0],
        [3.78, -6],
        [4.04, 0],
      ],
      Lo: [
        [0, 1],
        [0.66, 0.7],
        [0.86, 0],
        [0.96, 1.14],
        [1.3, 1],
      ],
      Ro: [
        [0, 1],
        [0.68, 0.7],
        [0.88, 0],
        [0.98, 1.14],
        [1.32, 1],
        [3.78, 0],
        [4.04, 1],
      ],
      Lb: [
        [0, 0],
        [0.86, 2],
        [0.96, 0],
      ],
      Rb: [
        [0, 0],
        [3.78, -4],
        [4.04, 0],
      ],
      Ly: [
        [0, 0],
        [1.02, -2],
        [1.4, 0],
        [3.78, -1.6],
        [4.04, 0],
      ],
      Ry: [
        [0, 0],
        [1.04, -2],
        [1.42, 0],
      ],
    },
  },
  // holding the wait at the end: lids lowered, short quick lines like a pen across a page, a dip at each line's end
  write: {
    T: 2.4,
    tracks: {
      x: [
        [0, -4],
        [0.5, 4, "ramp"],
        [0.62, -4],
        [1.12, 4, "ramp"],
        [1.24, -4],
        [1.74, 3, "ramp"],
        [1.86, -4],
      ],
      y: [
        [0, 0],
        [0.5, 0],
        [0.56, 2],
        [0.7, 0],
        [1.12, 0],
        [1.18, 2],
        [1.32, 0],
        [1.74, 0],
        [1.8, 2],
        [1.94, 0],
      ],
      rot: [
        [0, -1.5],
        [0.5, 1.5, "ramp"],
        [0.62, -1.5],
        [1.12, 1.5, "ramp"],
        [1.24, -1.5],
        [1.74, 1, "ramp"],
        [1.86, -1.5],
      ],
      Lo: [[0, 0.74]],
      Ro: [[0, 0.74]],
      Ld: [[0, 1]],
      Rd: [[0, 1]],
    },
  },
  // watching something below it land: eyes down, one blink
  watch: {
    T: 4.0,
    tracks: {
      Ly: [[0, 2]],
      Ry: [[0, 2]],
      y: [[0, 1]],
      rot: [[0, 2]],
      Lo: [
        [0, 1],
        [2.6, 0],
        [2.7, 1],
      ],
      Ro: [
        [0, 1],
        [2.63, 0],
        [2.73, 1],
      ],
      Lb: [
        [0, 0],
        [2.6, 2],
        [2.7, 0],
      ],
      Rb: [
        [0, 0],
        [2.63, 2],
        [2.73, 0],
      ],
    },
  },
  read: {
    T: 2.6,
    tracks: {
      x: [
        [0, -5],
        [1.0, 5, "ramp"],
        [1.12, -5],
        [2.12, 5, "ramp"],
        [2.24, -5],
      ],
      rot: [
        [0, -2],
        [1.0, 2, "ramp"],
        [1.12, -2],
        [2.12, 2, "ramp"],
        [2.24, -2],
      ],
      y: [
        [0, -1],
        [1.12, 1.6],
        [2.24, -1],
      ],
      Lo: [[0, 0.8]],
      Ro: [[0, 0.8]],
      Ld: [[0, 1]],
      Rd: [[0, 1]],
    },
  },
  nod: {
    T: 2.4,
    tracks: {
      y: [
        [0, 0],
        [0.1, -2],
        [0.2, 6],
        [0.36, 0],
      ],
      rot: [
        [0, 0],
        [0.2, 4],
        [0.36, 0],
      ],
      sq: [
        [0, 0],
        [0.1, -0.04],
        [0.22, 0.1],
        [0.34, 0],
      ],
      Lo: [
        [0, 1],
        [0.2, 0.55],
        [0.44, 1],
      ],
      Ro: [
        [0, 1],
        [0.22, 0.55],
        [0.46, 1],
      ],
      Ld: [[0, 1]],
      Rd: [[0, 1]],
      Lb: [
        [0, 0],
        [0.2, 2],
        [0.44, 0],
      ],
      Rb: [
        [0, 0],
        [0.22, 2],
        [0.46, 0],
      ],
    },
  },
  curious: {
    T: 4.2,
    tracks: {
      rot: [
        [0, 0],
        [0.22, -3],
        [0.38, 12],
        [3.0, 0],
      ],
      x: [
        [0, 0],
        [0.38, 3],
        [3.0, 0],
      ],
      y: [
        [0, 0],
        [0.38, -2],
        [3.0, 0],
      ],
      Ry: [
        [0, 0],
        [0.44, -5],
        [3.0, 0],
      ],
      Ro: [
        [0, 1],
        [0.44, 1.1],
        [1.9, 0],
        [2.0, 1.1],
        [3.0, 1],
      ],
      Lo: [
        [0, 1],
        [0.44, 0.72],
        [1.9, 0],
        [2.0, 0.72],
        [3.0, 1],
      ],
      Lb: [
        [0, 0],
        [0.44, 1.5],
        [3.0, 0],
      ],
    },
  },
  wink: {
    T: 3.0,
    tracks: {
      rot: [
        [0, 0],
        [0.3, -2.5],
        [0.45, 7],
        [1.1, 0],
      ],
      y: [
        [0, 0],
        [0.3, 1],
        [0.45, -2],
        [1.1, 0],
      ],
      sq: [
        [0, 0],
        [0.3, 0.05],
        [0.45, -0.03],
        [0.6, 0],
      ],
      Ro: [
        [0, 1],
        [0.45, 0],
        [0.86, 1],
      ],
      Rb: [
        [0, 0],
        [0.45, -4],
        [0.86, 0],
      ],
      Rrot: [
        [0, 0],
        [0.45, -6],
        [0.9, 0],
      ],
      Ry: [
        [0, 0],
        [0.45, 2],
        [0.86, 0],
      ],
      Ly: [
        [0, 0],
        [0.45, -2],
        [0.9, 0],
      ],
      Lo: [
        [0, 1],
        [0.45, 1.06],
        [0.9, 1],
      ],
    },
  },
  away: {
    T: 3.8,
    tracks: {
      Lx: [
        [0, 0],
        [0.28, -4],
        [0.6, -1],
        [2.1, 2],
        [2.36, 0],
      ],
      Rx: [
        [0, 0],
        [0.28, -4],
        [0.6, -1],
        [2.1, 2],
        [2.36, 0],
      ],
      x: [
        [0, 0],
        [0.4, -9],
        [2.1, 0],
      ],
      rot: [
        [0, 0],
        [0.4, -7],
        [2.1, 0],
      ],
      y: [
        [0, 0],
        [0.4, 1.5],
        [2.1, 0],
      ],
      Lo: [
        [0, 1],
        [0.4, 0.84],
        [2.0, 0],
        [2.1, 1],
      ],
      Ro: [
        [0, 1],
        [0.4, 0.84],
        [2.03, 0],
        [2.13, 1],
      ],
    },
  },
  surprise: {
    T: 3.2,
    tracks: {
      y: [
        [0, 0],
        [0.12, 3],
        [0.24, -10],
        [0.5, 0],
      ],
      sq: [
        [0, 0],
        [0.12, 0.12],
        [0.24, -0.05],
        [0.5, 0],
      ],
      Lo: [
        [0, 1],
        [0.12, 0.6],
        [0.24, 1.22],
        [1.4, 1],
        [1.62, 0],
        [1.72, 1],
        [1.84, 0],
        [1.94, 1],
      ],
      Ro: [
        [0, 1],
        [0.12, 0.6],
        [0.24, 1.22],
        [1.4, 1],
        [1.64, 0],
        [1.74, 1],
        [1.86, 0],
        [1.96, 1],
      ],
      Ly: [
        [0, 0],
        [0.24, -3],
        [1.4, 0],
      ],
      Ry: [
        [0, 0],
        [0.24, -3],
        [1.4, 0],
      ],
      bb: [
        [0, 0],
        [0.24, 2],
        [0.6, 0],
      ],
    },
  },
  // long and slow: dozes off once a loop and catches itself
  rest: {
    T: 8.0,
    tracks: {
      Lo: [
        [0, 0.48],
        [4.4, 0.48],
        [5.4, 0.22, "ramp"],
        [5.65, 0.54],
        [6.1, 0.48],
      ],
      Ro: [
        [0, 0.48],
        [4.4, 0.48],
        [5.4, 0.22, "ramp"],
        [5.67, 0.54],
        [6.12, 0.48],
      ],
      Ld: [[0, 1]],
      Rd: [[0, 1]],
      Lb: [[0, 1.5]],
      Rb: [[0, 1.5]],
      y: [
        [0, 3],
        [4.4, 3.6, "ramp"],
        [5.4, 4.6, "ramp"],
        [5.65, 2],
        [6.1, 3],
      ],
      rot: [
        [0, 0],
        [4.4, -1, "ramp"],
        [5.4, -3.5, "ramp"],
        [5.65, 1],
        [6.1, 0],
      ],
    },
  },
  // from Resting, the first keystroke: a startle, lids snap open, two blinks, then Listening (and, on the board, back
  // to rest)
  wake: {
    T: 5.0,
    tracks: {
      Lo: [
        [0, 0.48],
        [0.7, 0.3],
        [0.82, 1.12],
        [1.2, 1],
        [1.4, 0],
        [1.48, 1],
        [1.6, 0],
        [1.68, 1],
        [3.6, 0.48],
      ],
      Ro: [
        [0, 0.48],
        [0.7, 0.3],
        [0.84, 1.12],
        [1.22, 1],
        [1.42, 0],
        [1.5, 1],
        [1.62, 0],
        [1.7, 1],
        [3.62, 0.48],
      ],
      Ld: [
        [0, 1],
        [1.3, 0],
        [3.5, 1],
      ],
      Rd: [
        [0, 1],
        [1.3, 0],
        [3.5, 1],
      ],
      Lb: [
        [0, 1.5],
        [0.82, 0],
        [3.6, 1.5],
      ],
      Rb: [
        [0, 1.5],
        [0.84, 0],
        [3.6, 1.5],
      ],
      y: [
        [0, 3],
        [0.7, 4],
        [0.82, -5],
        [1.15, 0],
        [3.6, 3],
      ],
      sq: [
        [0, 0],
        [0.7, 0.07],
        [0.82, -0.04],
        [1.0, 0],
      ],
      rot: [
        [0, 0],
        [0.82, 4],
        [1.1, -2],
        [1.35, 0],
      ],
    },
  },
  // Loading (UI Design, 2026-12-08, board LoadingStates): the spectacles look along a shelf you can't see, left, a
  // blink, right, then back with a small hop, as if they found it; and round again.
  fetch: {
    T: 3.2,
    tracks: {
      Lx: [
        [0, 0],
        [0.24, -9],
        [1.02, -9],
        [1.26, 9],
        [2.04, 9],
        [2.28, 0],
      ],
      Rx: [
        [0, 0],
        [0.27, -9],
        [1.05, -9],
        [1.29, 9],
        [2.07, 9],
        [2.31, 0],
      ],
      x: [
        [0, 0],
        [0.32, -5],
        [1.02, -5],
        [1.36, 5],
        [2.04, 5],
        [2.36, 0],
      ],
      rot: [
        [0, 0],
        [0.32, -5],
        [1.02, -5],
        [1.36, 5],
        [2.04, 5],
        [2.36, 0],
      ],
      y: [
        [0, 0],
        [2.36, 0],
        [2.44, 1.6],
        [2.56, -5],
        [2.86, 0],
      ],
      sq: [
        [0, 0],
        [2.44, 0.08],
        [2.56, -0.04],
        [2.74, 0],
      ],
      Lo: [
        [0, 1],
        [0.66, 1],
        [0.74, 0],
        [0.84, 1],
        [2.56, 1.12],
        [2.9, 1],
      ],
      Ro: [
        [0, 1],
        [0.69, 1],
        [0.77, 0],
        [0.87, 1],
        [2.56, 1.12],
        [2.9, 1],
      ],
      Lb: [
        [0, 0],
        [0.74, 2],
        [0.84, 0],
      ],
      Rb: [
        [0, 0],
        [0.77, 2],
        [0.87, 0],
      ],
    },
  },
};

/** Opacity keys, linear between them: the entrance fades in while it drops. (The board's fade out at 9.5s hid its
 * loop's reset; the app hands over before then.) */
export const OP: Partial<Record<ExpressionName, [number, number][]>> = {
  enter: [
    [0, 0],
    [0.12, 0],
    [0.3, 1],
    [9.5, 1],
    [9.72, 0],
    [10.0, 0],
  ],
};

/** Spring overrides [stiffness, damping] per channel while an expression plays. */
export const OVER: Partial<Record<ExpressionName, Partial<Record<Channel, [number, number]>>>> = {
  enter: { y: [240, 0.62] },
};

/** The one-shots: they play to `end`, then hand over (to listening, unless the parent says otherwise). Expressions
 * not listed loop. On the board every expression loops with a still tail, or a return to its start pose, so the loop
 * can close; here each ends once its last move has mostly settled, and before any such return, since the next
 * expression's springs carry on from wherever these leave them:
 * - enter ends where its float begins (5.2s): the float is listening's, and its 9.6s tail is the board's reset.
 * - wake ends after its two blinks (2.3s): its 3.5s return to resting is the board's loop back to rest.
 * - curious holds at 2.9s, the head still tilted, rather than its 3.0s return to rest: on the board it holds until
 *   the member's first keystroke, so by default it stays there until the parent changes the expression. */
export const ONCE: Partial<Record<ExpressionName, { end: number }>> = {
  hello: { end: 2.0 },
  wink: { end: 1.7 },
  nod: { end: 1.0 },
  away: { end: 2.9 },
  surprise: { end: 2.5 },
  wake: { end: 2.3 },
  enter: { end: 5.2 },
  curious: { end: 2.9 },
};
