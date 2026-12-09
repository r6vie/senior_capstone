import { describe, expect, it } from "vitest";
import {
  dictatedAnswer,
  hear,
  LOOK_GAP_MS,
  newContent,
  sentenceEnded,
  steady,
  waitFor,
  worthALook,
} from "./looks";

describe("when the Librarian looks", () => {
  it("looks when a sentence ends, or a line breaks", () => {
    expect(worthALook("", "I fixed the office printer.", false)).toBe(true);
    expect(worthALook("", "i fixed the office printer\n", false)).toBe(true);
    expect(worthALook("", "I fixed the office printer twice over", false)).toBe(false);
    expect(sentenceEnded("One", "One. Two")).toBe(true);
  });

  it("looks after a pause with no sentence ended, for those who don't punctuate", () => {
    expect(worthALook("", "i fixed the office printer twice over", true)).toBe(true);
  });

  it("reads hello. hello. hello. once, and text pasted again not at all", () => {
    const first = "hello. hello there everyone, good morning.";
    expect(worthALook("", first, false)).toBe(true);
    expect(worthALook(first, `${first} hello. hello. hello.`, false)).toBe(false);
    expect(worthALook(first, `${first} ${first}`, true)).toBe(false);
    expect(newContent(first, `${first} hello.`).words).toBe(0);
  });

  it("needs enough new words: about four, or 25 characters of them", () => {
    expect(worthALook("I fixed the office printer.", "I fixed the office printer. It ran.", false)).toBe(
      false,
    );
    expect(worthALook("I fixed it.", "I fixed it. Then the whole floor called me.", false)).toBe(true);
  });

  it("starts looks at least five seconds apart, holding an early one rather than dropping it", () => {
    expect(waitFor(10_000, 10_000 + LOOK_GAP_MS)).toBe(0);
    expect(waitFor(10_000, 12_000)).toBe(LOOK_GAP_MS - 2000);
  });

  it("while dictating reads a word once it has stood for three seconds, final or not", () => {
    let heard = hear({ words: [], since: [] }, "We count it every", 0);
    // At 2 s nothing has stood long enough.
    expect(steady(heard, 2000)).toBe("");
    // The recognizer cleans "Fry" up to "Friday" at 2.5 s: that word's clock starts again.
    heard = hear(heard, "We count it every Fry", 1000);
    heard = hear(heard, "We count it every Friday.", 2500);
    expect(steady(heard, 3200)).toBe("We count it every");
    expect(steady(heard, 5600)).toBe("We count it every Friday.");
    const answer = dictatedAnswer("I run the stockroom.", heard, 5600);
    expect(answer).toBe("I run the stockroom. We count it every Friday.");
    expect(worthALook("I run the stockroom.", answer, false)).toBe(true);
  });
});
