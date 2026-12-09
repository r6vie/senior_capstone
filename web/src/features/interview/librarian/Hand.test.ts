import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { CAVEAT } from "./caveatGlyphs";

// Josef 2026-12-08: the red pen's tall letters lost their tops, and "?" its edge as it was rubbed out. Whatever clips
// to a letter's or the hand's box (Safari's layer for a letter with its own opacity and turn, the eraser's mask) gets
// the room in Librarian.css; this holds that room to the ink of every glyph the hand can draw.
const css = readFileSync(resolve(__dirname, "Librarian.css"), "utf8");
const room = (name: string) => {
  const found = css.match(new RegExp(`--ink-room-${name}:\\s*([\\d.]+)em`));
  if (!found) throw new Error(`--ink-room-${name} is gone`);
  return Number(found[1]) * CAVEAT.unitsPerEm;
};

/** How far each glyph's outline reaches past its box: before 0, past its advance, above and below the baseline. */
function reach() {
  let left = 0;
  let right = 0;
  let above = 0;
  let below = 0;
  for (const [advance, d] of Object.values(CAVEAT.glyphs) as [number, string][]) {
    // Every point of the path, control points too: the outline lies inside them.
    const numbers = (d.match(/-?\d+(?:\.\d+)?/g) ?? []).map(Number);
    for (let i = 0; i + 1 < numbers.length; i += 2) {
      const x = numbers[i] as number;
      const y = numbers[i + 1] as number;
      left = Math.max(left, -x);
      right = Math.max(right, x - advance);
      above = Math.max(above, -y);
      below = Math.max(below, y);
    }
  }
  return { left, right, above, below };
}

describe("the red pen's room for its ink", () => {
  const ink = reach();

  it("covers every glyph's reach past its advance and before its start", () => {
    expect(room("right")).toBeGreaterThanOrEqual(ink.right);
    expect(room("left")).toBeGreaterThanOrEqual(ink.left);
  });

  it("covers every glyph above and below the box a line of the hand gives it", () => {
    // The tightest line is the note's, at line-height 1: its box ends half a leading inside the font's ascender and
    // descender, which are themselves inside the box.
    const ascender = CAVEAT.ascender;
    const descender = -CAVEAT.descender;
    const halfLeading = (CAVEAT.unitsPerEm - (ascender + descender)) / 2;
    expect(ascender + halfLeading + room("y")).toBeGreaterThanOrEqual(ink.above);
    expect(descender + halfLeading + room("y")).toBeGreaterThanOrEqual(ink.below);
  });

  it("is given to the erasing hand's mask and to each letter's layer", () => {
    // Every rule for exactly this selector, together.
    const rules = (selector: string) =>
      css
        .split("}")
        .filter((block) => block.split("{")[0]?.trim().split(/\n/).at(-1) === selector)
        .join("}");
    for (const selector of ['.lib-hand[data-life="erasing"]', ".lib-g"]) {
      expect(rules(selector)).toMatch(
        /padding: var\(--ink-room-y\) var\(--ink-room-right\) var\(--ink-room-y\) var\(--ink-room-left\)/,
      );
    }
  });
});
