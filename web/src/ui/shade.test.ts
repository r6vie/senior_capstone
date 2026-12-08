import { describe, expect, it } from "vitest";
import { bayGrid, bookShade, cells, dot, floorGrid, hexOf, mix, rgbOf, slotShade } from "./shade";

const page = { paper: "#f7f5ef", ink: "#111111" };

describe("shadow 3", () => {
  it("reads and writes colours", () => {
    expect(rgbOf("#fff")).toEqual([255, 255, 255]);
    expect(rgbOf("3a2c4a")).toEqual([58, 44, 74]);
    expect(hexOf(mix([0, 0, 0], [255, 255, 255], 0.5))).toBe("#808080");
  });

  it("takes whole cells only, by their dot's centre", () => {
    const grid = floorGrid("#336699", 400, page);
    const found = cells(grid, 0, 0, 14, 7);
    // Centres at 3.5 and 10.5 across, 3.5 down: the cell whose centre would be 17.5 is left out.
    expect(found).toEqual([
      [3.5, 3.5],
      [10.5, 3.5],
    ]);
  });

  it("darkens and grows the dot with the shade, and leaves it as it is at none", () => {
    const grid = floorGrid("#336699", 400, page);
    const none = dot(grid, 0, 399);
    const full = dot(grid, 1, 399);
    expect(none.r).toBeCloseTo(grid.r);
    expect(none.fill).toBe("#336699");
    expect(full.r).toBeGreaterThan(none.r);
    expect(full.r).toBeLessThan(grid.step / 2);
    const lum = (hex: string) => rgbOf(hex).reduce((sum, value) => sum + value, 0);
    expect(lum(full.fill)).toBeLessThan(lum(none.fill));
  });

  it("makes a faded backdrop's shade read anyway", () => {
    const grid = bayGrid(200, page);
    // At the top the bay's dots are not there at all; a shade there still shows.
    expect(dot(grid, 0, 0).fill).toBe(page.paper);
    expect(dot(grid, 0.8, 0).fill).not.toBe(page.paper);
  });

  it("shades beside a book, fading out over its reach, and none above its top", () => {
    const grid = floorGrid("#336699", 600, page);
    const shade = bookShade(grid, 100, 200, 176, 260);
    const edge = 276;
    expect(shade.length).toBeGreaterThan(0);
    for (const cell of shade) {
      expect(cell.cx).toBeGreaterThanOrEqual(edge - 2 * grid.step);
      expect(cell.cx).toBeLessThanOrEqual(edge + 34);
      expect(cell.cy).toBeGreaterThan(200);
    }
    const near = shade.find((cell) => cell.cx > edge && cell.cx < edge + 7 && cell.cy > 300);
    const far = shade.find((cell) => cell.cx > edge + 21 && cell.cy === near?.cy);
    expect(near && far && near.r > far.r).toBe(true);
  });

  it("fills an empty place evenly", () => {
    const grid = floorGrid("#336699", 600, page);
    const shade = slotShade(grid, 0, 400, 70, 70);
    expect(shade).toHaveLength(100);
    expect(new Set(shade.map((cell) => cell.r)).size).toBe(1);
  });
});
