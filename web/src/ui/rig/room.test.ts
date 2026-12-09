import { describe, expect, it } from "vitest";
import { EX, type ExpressionName } from "./expressions";
import { ROOM } from "./LibrarianRig";
import { RigState } from "./rig";

// The rig's view box (-16 -14 136 68) and the lean it is drawn with (skewX(-7) translate(2.5 0)).
const BOX = { left: -16, top: -14, right: 120, bottom: 54 };
const SKEW = Math.tan((-7 * Math.PI) / 180);

/** Every point the spectacles reach while `name` plays for 8s, in the view box's units. */
function reach(name: ExpressionName, floor: boolean, fromSeconds = 0) {
  const rig = new RigState();
  rig.floor = floor;
  rig.play(name, "listen");
  const far = { left: Infinity, top: Infinity, right: -Infinity, bottom: -Infinity };
  for (let frame = 0; frame < 8 * 60; frame++) {
    rig.step(1 / 60);
    if (rig.opacity < 0.05 || frame < fromSeconds * 60) continue;
    const paths = rig.paths();
    for (const d of [paths.left, paths.right, paths.bridge]) {
      const pad = d === paths.bridge ? paths.bridgeWidth / 2 : 0;
      const numbers = (d.match(/-?\d+(?:\.\d+)?(?:e-?\d+)?/g) ?? []).map(Number);
      for (let at = 0; at + 1 < numbers.length; at += 2) {
        const y = numbers[at + 1] as number;
        const x = (numbers[at] as number) + 2.5 + SKEW * y;
        far.left = Math.min(far.left, x - pad);
        far.right = Math.max(far.right, x + pad);
        far.top = Math.min(far.top, y - pad);
        far.bottom = Math.max(far.bottom, y + pad);
      }
    }
  }
  return far;
}

describe("the room the spectacles' moves need (Josef 2026-12-08: the frames' top was cut off)", () => {
  const names = (Object.keys(EX) as ExpressionName[]).filter((name) => name !== "enter");
  it.each(names.flatMap((name) => [[name, false] as const, [name, true] as const]))(
    "%s (floor %s) stays inside the view box plus ROOM, which every place showing the rig leaves",
    (name, floor) => {
      const far = reach(name, floor);
      expect(far.top).toBeGreaterThanOrEqual(BOX.top - ROOM.top);
      expect(far.right).toBeLessThanOrEqual(BOX.right + ROOM.right);
      expect(far.bottom).toBeLessThanOrEqual(BOX.bottom + ROOM.bottom);
      expect(far.left).toBeGreaterThanOrEqual(BOX.left - ROOM.left);
    },
  );

  it("enter, once its drop has landed (when the rig stops clipping it to the box), stays inside it plus ROOM", () => {
    for (const floor of [false, true]) {
      const far = reach("enter", floor, 0.55);
      expect(far.top).toBeGreaterThanOrEqual(BOX.top - ROOM.top);
      expect(far.right).toBeLessThanOrEqual(BOX.right + ROOM.right);
    }
  });
});
