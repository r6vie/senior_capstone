import { describe, expect, it } from "vitest";
import { halfHoursOf, span, stretchesOf, stretchLabel, weekLabel, weekStart } from "./time";

describe("checkout times", () => {
  it("turns stretches into half-hours and back, joining touching ones", () => {
    const at = (h: number, m = 0) => new Date(2026, 11, 10, h, m).toISOString();
    const slots = halfHoursOf([
      { start: at(10), end: at(11) },
      { start: at(11), end: at(12) },
      { start: at(15, 30), end: at(16) },
    ]);
    expect(slots.size).toBe(5);
    expect(stretchesOf(slots)).toEqual([
      { start: at(10), end: at(12) },
      { start: at(15, 30), end: at(16) },
    ]);
  });

  it("says times the way the boards do", () => {
    expect(stretchLabel(new Date(2026, 11, 10, 15, 30), new Date(2026, 11, 10, 17))).toBe("3:30–5");
    expect(span(new Date(2026, 11, 10, 16), 30)).toBe("4:00 to 4:30 PM");
    expect(span(new Date(2026, 11, 10, 11, 45), 30)).toBe("11:45 AM to 12:15 PM");
    expect(weekLabel(weekStart(new Date(2026, 11, 10)))).toBe("December 7 to 13");
    expect(weekLabel(new Date(2026, 10, 30))).toBe("November 30 to December 6");
  });
});
