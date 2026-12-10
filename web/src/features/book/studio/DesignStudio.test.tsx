import { cleanup, render } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { BOOK_ARTS } from "../../../ui/art/bookArt";
import { StudioPanel } from "./DesignStudio";

afterEach(cleanup);

describe("StudioPanel", () => {
  it("never scrolls the grid, on opening or on a new design", () => {
    const scrollTo = vi.fn();
    Element.prototype.scrollTo = scrollTo;
    Element.prototype.scrollIntoView = scrollTo;
    const panel = (at: number) => (
      <StudioPanel
        trying={BOOK_ARTS[at] as (typeof BOOK_ARTS)[number]}
        title="The Night Shift Knows"
        author="Maya Okafor"
        backLabel="Back"
        onTry={() => undefined}
        onUse={() => undefined}
        onBack={() => undefined}
      />
    );
    const view = render(panel(0));
    view.rerender(panel(7));
    view.rerender(panel(21));
    expect(scrollTo).not.toHaveBeenCalled();
  });
});
