import { afterEach, describe, expect, it, vi } from "vitest";
import { fitting } from "./Prompt";

describe("the prompt's examples", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  // Each character is 5px wide in this stand-in font.
  const measured = () =>
    vi
      .spyOn(HTMLCanvasElement.prototype, "getContext")
      .mockReturnValue({ font: "", measureText: (text: string) => ({ width: text.length * 5 }) } as never);

  it("shows only the examples whose whole line fits", () => {
    measured();
    const line = "Ask anything, like “grant writing”".length * 5;
    const examples = ["grant writing", "robotics in Cleveland"];
    expect(fitting(examples, document.createElement("span"), line)).toEqual(["grant writing"]);
  });

  it("shows none when none fits, never one cut short against the dozing spectacles (UI Design re-check 12-08)", () => {
    measured();
    expect(fitting(["grant writing", "taking a year off"], document.createElement("span"), 120)).toEqual([]);
  });

  it("shows them all where nothing can be measured", () => {
    expect(fitting(["grant writing"], document.createElement("span"), 0)).toEqual(["grant writing"]);
  });
});
