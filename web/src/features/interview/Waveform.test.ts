import { columnOpacity, dotsFor, maxDots } from "./Waveform";

describe("the dictation waveform", () => {
  it("fits 7 whole dots in 48px and 5 in the phone's 34px", () => {
    expect(maxDots(48)).toBe(7);
    expect(maxDots(34)).toBe(5);
  });

  it("draws silence as one dot and loudness as an odd count, never more than fits", () => {
    expect(dotsFor(0, 7)).toBe(1);
    for (const rms of [0.001, 0.01, 0.05, 0.1, 0.3, 1]) {
      const dots = dotsFor(rms, 7);
      expect(dots % 2).toBe(1);
      expect(dots).toBeLessThanOrEqual(7);
    }
    expect(dotsFor(1, 7)).toBe(7);
  });

  it("fades whole columns to nothing at both ends", () => {
    expect(columnOpacity(0, 100)).toBe(0);
    expect(columnOpacity(99, 100)).toBe(0);
    expect(columnOpacity(50, 100)).toBe(1);
    expect(columnOpacity(7, 100)).toBeGreaterThan(0);
    expect(columnOpacity(7, 100)).toBeLessThan(1);
  });
});
