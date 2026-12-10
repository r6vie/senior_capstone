import { render } from "@testing-library/react";
import type { Rect } from "./AnswerText";
import { Ink } from "./Ink";
import type { DrawnMark, ShownMark } from "./useLibrarian";

const line = (left: number, width: number, top = 40): Rect[] => [{ left, top, width, height: 24 }];
const shown = (id: string, move: DrawnMark["move"], anchor: string, note: string): ShownMark => ({
  mark: { id, move, anchor, occurrence: 1, note },
  life: "resting",
});

function notesOf(container: HTMLElement) {
  return [...container.querySelectorAll<HTMLElement>(".lib-note")].map((note) => ({
    left: Number.parseFloat(note.style.left),
    text: note.textContent ?? "",
  }));
}

describe("notes over one line", () => {
  it("never overlap: each moves right past the one before it", () => {
    // Three marks a word or two apart, each with a note longer than its words.
    const marks = [
      shown("a", "underline", "stockroom", "how big was it?"),
      shown("b", "circle", "hardware", "which store?"),
      shown("c", "question", "counted", "who counted?"),
    ];
    const rects = new Map([
      ["a", line(120, 90)],
      ["b", line(230, 80)],
      ["c", line(330, 70)],
    ]);
    const { container } = render(<Ink marks={marks} rects={rects} />);
    const notes = notesOf(container).sort((x, y) => x.left - y.left);
    expect(notes.map((note) => note.text)).toEqual(["how big was it?", "which store?", "who counted?"]);
    // Caveat runs about 0.42em a letter at 23px: each note ends before the next begins, with room between.
    for (let index = 1; index < notes.length; index++) {
      const [before, after] = [notes[index - 1], notes[index]] as [(typeof notes)[0], (typeof notes)[0]];
      expect(after.left).toBeGreaterThanOrEqual(before.left + before.text.length * 23 * 0.42 + 6 + 14);
    }
  });

  it("leaves notes on different lines where their words are", () => {
    const marks = [shown("a", "underline", "stockroom", "how big?"), shown("b", "underline", "till", "why?")];
    const rects = new Map([
      ["a", line(120, 90, 40)],
      ["b", line(124, 40, 110)],
    ]);
    const { container } = render(<Ink marks={marks} rects={rects} />);
    for (const note of notesOf(container)) expect(note.left).toBeLessThan(130);
  });

  it("draws a circle round more than a short phrase, or onto a second line, as a highlight", () => {
    const marks = [
      shown("a", "circle", "we counted every single shelf", "weekly?"),
      shown("b", "circle", "my own", "still?"),
    ];
    const rects = new Map([
      ["a", line(10, 300)],
      ["b", [...line(400, 60), ...line(0, 30, 70)]],
    ]);
    const { container } = render(<Ink marks={marks} rects={rects} />);
    const moves = [...container.querySelectorAll<HTMLElement>(".lib-mark")].map((mark) => mark.dataset.move);
    expect(moves).toEqual(["highlight", "highlight"]);
    expect(container.querySelector(".lib-loop")).toBeNull();
  });
});

describe("an underline", () => {
  /** How far each stroke's right end drifts from its left, in px, from its turn and its line's width. */
  function drifts(container: HTMLElement) {
    return [...container.querySelectorAll<HTMLElement>(".lib-stroke")].map((stroke) => {
      const turn = Number.parseFloat(stroke.style.getPropertyValue("--r"));
      return Math.tan((turn * Math.PI) / 180) * Number.parseFloat(stroke.style.width);
    });
  }

  it("drifts the same few px on a long line as on a short one, never up into the words (Josef, 2026-12-10)", () => {
    for (const id of ["a", "b", "c", "d", "e", "f", "g", "h"]) {
      const marks = [shown(id, "underline", "stockroom", "which?")];
      for (const width of [40, 620]) {
        const { container, unmount } = render(<Ink marks={marks} rects={new Map([[id, line(10, width)]])} />);
        const [drift] = drifts(container);
        expect(drift).toBeGreaterThanOrEqual(-0.61);
        expect(drift).toBeLessThanOrEqual(1.61);
        unmount();
      }
    }
  });

  it("draws one stroke a line, none on the space a wrapped phrase broke at", () => {
    const marks = [shown("a", "underline", "nobody ever asked him how he knew", "why?")];
    const rects = new Map([["a", [...line(480, 300), ...line(780, 4), ...line(0, 120, 70)]]]);
    const { container } = render(<Ink marks={marks} rects={rects} />);
    expect([...container.querySelectorAll<HTMLElement>(".lib-stroke")].map((s) => s.style.width)).toEqual([
      "300px",
      "120px",
    ]);
  });
});
