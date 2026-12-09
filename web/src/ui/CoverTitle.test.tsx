import { render } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { CoverTitle, titleFit } from "./CoverTitle";

// The browser's canvas, measured: each letter as wide as the type is tall times 0.5.
function stubCanvas() {
  const paint = {
    font: "",
    measureText: (text: string) => ({
      width: text.length * 0.5 * Number.parseFloat(paint.font.split(" ")[2] ?? "0"),
    }),
  };
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(paint as never);
}
const TYPE = {
  fontStyle: "normal",
  fontWeight: "800",
  fontSize: "20px",
  fontFamily: "Barlow Condensed",
  letterSpacing: "0px",
  textTransform: "uppercase",
};

describe("a cover's title", () => {
  afterEach(() => vi.restoreAllMocks());

  it("keeps its own type when every word fits the measure", () => {
    stubCanvas();
    // The widest word, PARENTS, is 7 letters of 10px.
    expect(titleFit("For My Parents", TYPE, 70)).toBe(1);
  });

  it("is set just small enough for its longest word to fit whole", () => {
    stubCanvas();
    // TRANSLATING is 11 letters of 10px: 110px in a 100px measure.
    const fit = titleFit("Translating for My Parents", TYPE, 100);
    expect(fit).toBeLessThan(100 / 110);
    expect(fit).toBeGreaterThan(100 / 110 - 0.005);
  });

  it("draws the fitted title in its own block, its words unbroken", () => {
    const { container } = render(<CoverTitle title="Translating for My Parents" />);
    expect(container.querySelector(".book-title")?.textContent).toBe("Translating for My Parents");
  });
});
