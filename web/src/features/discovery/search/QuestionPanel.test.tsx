import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Question } from "./contract";
import { QuestionPanel } from "./QuestionPanel";

const options = [
  { label: "Getting in", book_ids: ["a"] },
  { label: "Staying", book_ids: ["b", "c"] },
  { label: "Leaving", book_ids: ["c"] },
];

function show(question: Question) {
  const onAnswer = vi.fn();
  const onDismiss = vi.fn();
  render(<QuestionPanel question={question} onAnswer={onAnswer} onDismiss={onDismiss} />);
  return { onAnswer, onDismiss };
}

afterEach(cleanup);

describe("QuestionPanel", () => {
  it("answers with a row's books, by click or by its number key", () => {
    const { onAnswer } = show({ question: "Which part?", options });
    expect(screen.getByRole("region", { name: "Which part?" })).toBe(document.activeElement);
    fireEvent.click(screen.getByRole("button", { name: /Staying/ }));
    expect(onAnswer).toHaveBeenLastCalledWith("Staying", ["b", "c"]);
    fireEvent.keyDown(document, { key: "3" });
    expect(onAnswer).toHaveBeenLastCalledWith("Leaving", ["c"]);
  });

  it("turns Something else into a field whose answer brings no books forward", () => {
    const { onAnswer } = show({ question: "Which part?", options });
    fireEvent.keyDown(document, { key: "4" });
    const field = screen.getByRole("textbox", { name: "Something else" });
    expect(document.activeElement).toBe(field);
    fireEvent.keyDown(field, { key: "1" });
    expect(onAnswer).not.toHaveBeenCalled();
    fireEvent.change(field, { target: { value: "Moving abroad" } });
    fireEvent.submit(field);
    expect(onAnswer).toHaveBeenCalledWith("Moving abroad", []);
  });

  it("closes on Esc", () => {
    const { onDismiss } = show({ question: "Which part?", options });
    fireEvent.keyDown(document, { key: "Escape" });
    expect(onDismiss).toHaveBeenCalled();
  });

  it("answers a scale from the keyboard", () => {
    const { onAnswer } = show({ question: "How far in?", kind: "scale", options });
    const slider = screen.getByRole("slider", { name: "Your answer" });
    expect(slider.getAttribute("aria-valuetext")).toBe("Staying");
    fireEvent.keyDown(slider, { key: "ArrowRight" });
    fireEvent.keyDown(slider, { key: "Enter" });
    expect(onAnswer).toHaveBeenCalledWith("Leaving", ["c"]);
  });

  it("joins any number of choices, each book once", () => {
    const { onAnswer } = show({ question: "Which?", kind: "any", options });
    const done = screen.getByRole("button", { name: "Done" }) as HTMLButtonElement;
    expect(done.disabled).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: /Staying/ }));
    fireEvent.click(screen.getByRole("button", { name: /Leaving/ }));
    fireEvent.click(done);
    expect(onAnswer).toHaveBeenCalledWith("Staying, Leaving", ["b", "c"]);
  });
});
