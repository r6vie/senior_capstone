import { render } from "@testing-library/react";
import { createElement } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { EX, type ExpressionName, listenTracks, nextBlink, ONCE } from "./expressions";
import { LibrarianRig } from "./LibrarianRig";
import { CH, CHANNELS, RigState, stillPaths, track } from "./rig";

// Printed by the board's rig.py: bake() of the rest pose, and of both lids closed.
const PY_REST = {
  left: "M23.5 0C27 0 30.5 0 34 0C41.2 0 47 5.8 47 13C47 17.7 47 22.3 47 27C47 34.2 41.2 40 34 40C30.5 40 27 40 23.5 40C20 40 16.5 40 13 40C5.8 40 0 34.2 0 27C0 22.3 0 17.7 0 13C0 5.8 5.8 0 13 0C16.5 0 20 0 23.5 0ZM23.5 11.5C26 11.5 28.5 11.5 31 11.5C33.2 11.5 35 13.3 35 15.5C35 18.5 35 21.5 35 24.5C35 26.7 33.2 28.5 31 28.5C28.5 28.5 26 28.5 23.5 28.5C21 28.5 18.5 28.5 16 28.5C13.8 28.5 12 26.7 12 24.5C12 21.5 12 18.5 12 15.5C12 13.3 13.8 11.5 16 11.5C18.5 11.5 21 11.5 23.5 11.5Z",
  right:
    "M80.5 0C84 0 87.5 0 91 0C98.2 0 104 5.8 104 13C104 17.7 104 22.3 104 27C104 34.2 98.2 40 91 40C87.5 40 84 40 80.5 40C77 40 73.5 40 70 40C62.8 40 57 34.2 57 27C57 22.3 57 17.7 57 13C57 5.8 62.8 0 70 0C73.5 0 77 0 80.5 0ZM80.5 11.5C83 11.5 85.5 11.5 88 11.5C90.2 11.5 92 13.3 92 15.5C92 18.5 92 21.5 92 24.5C92 26.7 90.2 28.5 88 28.5C85.5 28.5 83 28.5 80.5 28.5C78 28.5 75.5 28.5 73 28.5C70.8 28.5 69 26.7 69 24.5C69 21.5 69 18.5 69 15.5C69 13.3 70.8 11.5 73 11.5C75.5 11.5 78 11.5 80.5 11.5Z",
  bridge: "M40.4 13.5Q52 13.5 63.6 13.5",
  bridgeWidth: 11,
};
const PY_CLOSED_LEFT =
  "M23.5 8C28.1 8 32.6 8 37.2 8C41 8 44.2 11.1 44.2 15C44.2 15 44.2 15 44.2 15C44.2 18.9 41 22 37.2 22C32.6 22 28.1 22 23.5 22C18.9 22 14.4 22 9.8 22C6 22 2.8 18.9 2.8 15C2.8 15 2.8 15 2.8 15C2.8 11.1 6 8 9.8 8C14.4 8 18.9 8 23.5 8ZM23.5 15C23.5 15 23.5 15 23.5 15C23.5 15 23.5 15 23.5 15C23.5 15 23.5 15 23.5 15C23.5 15 23.5 15 23.5 15C23.5 15 23.5 15 23.5 15C23.5 15 23.5 15 23.5 15C23.5 15 23.5 15 23.5 15C23.5 15 23.5 15 23.5 15C23.5 15 23.5 15 23.5 15C23.5 15 23.5 15 23.5 15Z";

const numbers = (d: string) => (d.match(/-?\d+(\.\d+)?/g) ?? []).map(Number);
const frameNumbers = (r: RigState) => {
  const p = r.paths();
  return [...numbers(p.left), ...numbers(p.right), ...numbers(p.bridge), p.bridgeWidth];
};
const maxDiff = (a: number[], b: number[]) =>
  Math.max(...a.map((v, j) => Math.abs(v - (b[j] ?? Number.NaN))));
const run = (r: RigState, seconds: number, dt = 1 / 60) => {
  for (let i = 0; i < Math.round(seconds / dt); i++) r.step(dt);
};

describe("the rig", () => {
  it("draws the rest pose exactly as the board's still() does", () => {
    expect(stillPaths()).toEqual(PY_REST);
    expect(new RigState().paths()).toEqual(PY_REST);
    const closed = stillPaths([0, 0]);
    expect(closed.left).toBe(PY_CLOSED_LEFT);
    expect(closed.bridge).toBe("M38.4 13.5Q52 13.5 65.6 13.5");
    expect(closed.bridgeWidth).toBe(9); // 9.02, to one decimal as the board writes it
  });

  it("keeps the rest pose within the glyph's 104 by 40", () => {
    const p = stillPaths();
    for (const d of [p.left, p.right])
      expect(d).toMatch(/^M[-\d. ]+(C[-\d. ]+){10}ZM[-\d. ]+(C[-\d. ]+){10}Z$/);
    const all = [...numbers(p.left), ...numbers(p.right)];
    const xs = all.filter((_, i) => i % 2 === 0);
    const ys = all.filter((_, i) => i % 2 === 1);
    expect([Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)]).toEqual([0, 104, 0, 40]);
  });

  it("reads step and ramp keys", () => {
    const keys: [number, number, "step" | "ramp"][] = [
      [0, 0, "step"],
      [1, 10, "step"],
      [2, 20, "ramp"],
    ];
    expect(track(keys, 0.5)).toBe(0);
    expect(track(keys, 1)).toBe(10);
    expect(track(keys, 1.5)).toBe(15);
    expect(track(keys, 3)).toBe(20);
    expect(track([[0.5, 3]], 0)).toBe(3);
  });

  it("never jumps when the expression changes mid-move", () => {
    const sequence: ExpressionName[] = ["hello", "surprise", "wink", "read", "away", "rest", "wake", "nod"];
    const FRAMES = 18;
    // The same run, switching expression every FRAMES frames for the first `switches` switches.
    const replay = (switches: number, frames: number) => {
      const r = new RigState(() => 0.5);
      for (let f = 0; f < frames; f++) {
        const name = f % FRAMES === 0 && f / FRAMES <= switches ? sequence[f / FRAMES] : undefined;
        if (name) r.play(name);
        r.step(1 / 60);
      }
      return r;
    };
    for (let s = 1; s < sequence.length; s++) {
      const at = s * FRAMES;
      const switched = replay(s, at + 1);
      const carried = replay(s - 1, at + 1);
      // A switch only steers the springs, as any step key does: one frame on, the pose is a fraction of a lid's
      // travel (26 units) from where carrying on would have put it.
      expect(maxDiff(frameNumbers(switched), frameNumbers(carried))).toBeLessThan(8);
      expect(frameNumbers(replay(s, at))).toEqual(frameNumbers(replay(s - 1, at)));
    }
    const r = replay(sequence.length, sequence.length * FRAMES + 60);
    expect(r.expression).toBe("listen");
    // and frame to frame the whole way, nothing faster than a lid shutting (about 12 units a frame)
    const whole = new RigState(() => 0.5);
    let prev = frameNumbers(whole);
    for (let f = 0; f < sequence.length * FRAMES; f++) {
      const name = f % FRAMES === 0 ? sequence[f / FRAMES] : undefined;
      if (name) whole.play(name);
      whole.step(1 / 60);
      const now = frameNumbers(whole);
      expect(now).toHaveLength(prev.length);
      expect(maxDiff(now, prev)).toBeLessThan(15);
      prev = now;
    }
  });

  it("settles back to rest after a one-shot ends", () => {
    const r = new RigState(() => 0.5);
    r.play("surprise");
    run(r, (ONCE.surprise?.end ?? 0) + 0.1);
    expect(r.expression).toBe("listen");
    // listening's bob and tilt are the only moves; give them a still moment, where its drift crosses zero
    r.play("listen");
    run(r, 3.9);
    for (const c of CHANNELS) {
      if (c === "y" || c === "rot") continue;
      expect(Math.abs(r.springs[c].x - CH[c][0])).toBeLessThan(0.02);
    }
  });

  it("holds curious at its tilt until told otherwise", () => {
    const r = new RigState();
    r.play("curious");
    run(r, 6);
    expect(r.expression).toBe("curious");
    expect(r.springs.rot.x).toBeGreaterThan(1);
    r.play("curious", "listen");
    run(r, 3.1);
    expect(r.expression).toBe("listen");
  });

  it("puts listening's blinks 6 to 10 seconds apart", () => {
    let at = nextBlink(null, Math.random);
    for (let i = 0; i < 200; i++) {
      const next = nextBlink(at, Math.random);
      const gap = EX.listen.T - at + next;
      expect(gap).toBeGreaterThanOrEqual(6);
      expect(gap).toBeLessThanOrEqual(10);
      at = next;
    }
    expect(listenTracks(5.2)).toEqual(EX.listen.tracks);
  });

  it("fades the entrance in from above", () => {
    const r = new RigState();
    r.play("enter");
    expect(r.opacity).toBe(0);
    expect(r.springs.y.x).toBe(-90);
    run(r, 1);
    expect(r.opacity).toBe(1);
    run(r, 4.3);
    expect(r.expression).toBe("listen");
  });

  it("survives a huge step", () => {
    const r = new RigState();
    r.play("hello");
    r.step(1 / 30);
    for (const v of frameNumbers(r)) expect(Number.isFinite(v)).toBe(true);
  });
});

describe("LibrarianRig", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("with reduced motion, draws the still glyph and never starts a frame loop", () => {
    vi.stubGlobal("matchMedia", (query: string) => ({ matches: query.includes("reduce"), media: query }));
    const raf = vi.fn();
    vi.stubGlobal("requestAnimationFrame", raf);
    const { container } = render(createElement(LibrarianRig, { expression: "hello" }));
    expect(raf).not.toHaveBeenCalled();
    const ds = [...container.querySelectorAll("path")].map((path) => path.getAttribute("d"));
    expect(ds).toEqual([PY_REST.left, PY_REST.right, PY_REST.bridge]);
    expect(container.querySelector("svg")?.getAttribute("aria-hidden")).toBe("true");
  });

  it("animates otherwise, and names itself when given a label", () => {
    vi.stubGlobal("matchMedia", (query: string) => ({ matches: false, media: query }));
    const raf = vi.fn(() => 1);
    vi.stubGlobal("requestAnimationFrame", raf);
    vi.stubGlobal("cancelAnimationFrame", vi.fn());
    const { container } = render(
      createElement(LibrarianRig, { expression: "listen", label: "The Librarian" }),
    );
    expect(raf).toHaveBeenCalled();
    const svg = container.querySelector("svg");
    expect(svg?.getAttribute("role")).toBe("img");
    expect(svg?.getAttribute("aria-label")).toBe("The Librarian");
  });
});

describe("the floor", () => {
  const deepest = (floor: boolean, expression: ExpressionName) => {
    const r = new RigState();
    r.floor = floor;
    r.play(expression);
    let worst = Number.NEGATIVE_INFINITY;
    for (let i = 0; i < 5 * 60; i++) {
      r.step(1 / 60);
      worst = Math.max(worst, r.belowRest());
    }
    return worst;
  };

  it("keeps the hello and the entrance from dipping below the spectacles' resting bottom line", () => {
    // Without it they do: the label under the welcome's spectacles was crossed (QC 12-07).
    expect(deepest(false, "hello")).toBeGreaterThan(1);
    expect(deepest(false, "enter")).toBeGreaterThan(1);
    expect(deepest(true, "hello")).toBeLessThanOrEqual(1e-6);
    expect(deepest(true, "enter")).toBeLessThanOrEqual(1e-6);
  });
});
