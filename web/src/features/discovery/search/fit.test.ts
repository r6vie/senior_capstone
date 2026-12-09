import { describe, expect, it } from "vitest";
import { between, fitStage, frontHeight, type Stack } from "./fit";

const STACK: Stack = { roomy: 443, tight: 204, lineless: 154 };
const front = (page: number, W: number) => page - frontHeight(W);

describe("fitting search to the window's height (Josef 2026-12-08)", () => {
  it("leaves a tall window as designed", () => {
    expect(fitStage(900, STACK, 300, 120)).toEqual({ squeeze: 0, W: 300, line: true });
  });

  it("closes the stack up first, keeping the books whole, just as far as it must", () => {
    const fit = fitStage(720, STACK, 300, 120);
    expect(fit.W).toBe(300);
    expect(fit.line).toBe(true);
    expect(fit.squeeze).toBeGreaterThan(0);
    expect(fit.squeeze).toBeLessThan(1);
    // The front book's top meets the stack's foot exactly.
    expect(front(720, 300)).toBeCloseTo(between(STACK.roomy, STACK.tight, fit.squeeze));
  });

  it("then makes the books smaller, never past the stack", () => {
    for (const page of [600, 500, 390]) {
      const fit = fitStage(page, STACK, 300, 120);
      expect(fit.squeeze).toBe(1);
      expect(fit.W).toBeLessThan(300);
      expect(front(page, fit.W)).toBeGreaterThanOrEqual(STACK.tight);
    }
  });

  it("then lets the line go, the books at their smallest", () => {
    const fit = fitStage(340, STACK, 300, 120);
    expect(fit).toEqual({ squeeze: 1, W: 120, line: false });
    expect(front(340, fit.W)).toBeGreaterThanOrEqual(STACK.lineless as number);
  });

  it("keeps a line that never goes, the books at their smallest", () => {
    const fit = fitStage(300, { roomy: 475, tight: 232 }, 300, 120);
    expect(fit).toEqual({ squeeze: 1, W: 120, line: true });
  });

  it("shrinks smoothly as the window does: nothing jumps", () => {
    let was = fitStage(1000, STACK, 300, 120);
    for (let page = 999; page >= 360; page--) {
      const fit = fitStage(page, STACK, 300, 120);
      expect(fit.squeeze).toBeGreaterThanOrEqual(was.squeeze);
      expect(was.W - fit.W).toBeLessThanOrEqual(1);
      expect(fit.W).toBeLessThanOrEqual(was.W);
      if (!was.line) expect(fit.line).toBe(false);
      was = fit;
    }
  });
});
