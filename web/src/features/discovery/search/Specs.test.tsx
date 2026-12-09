import { act, render } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Specs } from "./Specs";

// Josef 2026-12-08: as search opened, the hello lost the top of its frames. The spectacles rise from behind the book
// clipped by an inset on their own box, and the hello's lift reaches above that box (the rig's ROOM): an inset of 0
// on the top cut it for the whole rise. Every clip the spectacles take cuts only the edge it means to.

/** The four sides of an inset(), in CSS order. */
function sides(clip: string): string[] {
  const values = clip.slice("inset(".length, clip.indexOf(")")).trim().split(/\s+/);
  const [top, right = top, bottom = top, left = right] = values;
  return [top, right, bottom, left] as string[];
}
const outside = (value: string | undefined) => Boolean(value?.startsWith("-"));

describe("the spectacles' clips", () => {
  const { animate, getAnimations } = HTMLElement.prototype;
  afterEach(() => {
    HTMLElement.prototype.animate = animate;
    HTMLElement.prototype.getAnimations = getAnimations;
  });

  it("rise from behind the book cut at the bottom only, never at the top or sides", () => {
    const frames: Keyframe[][] = [];
    // jsdom has no Web Animations: the pop's keyframes are caught here.
    HTMLElement.prototype.animate = vi.fn((keyframes: Keyframe[]) => {
      frames.push(keyframes);
      return { cancel() {} } as unknown as Animation;
    });
    HTMLElement.prototype.getAnimations = vi.fn(() => []);
    act(() => {
      render(
        <Specs
          spot={{ kind: "point", x: 720, y: 228, w: 150 }}
          approach={{ kind: "pop", edge: 600 }}
          expression="hello"
        />,
      );
    });
    const clips = frames
      .flat()
      .flatMap((frame) => (typeof frame.clipPath === "string" ? [frame.clipPath] : []));
    expect(clips.length).toBeGreaterThan(0);
    for (const clip of clips) {
      const [top, right, , left] = sides(clip);
      expect([top, right, left].every(outside), clip).toBe(true);
    }
  });
});
