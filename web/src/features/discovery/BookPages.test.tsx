import { fireEvent, render, screen, within } from "@testing-library/react";
import { AuthorPlate, ChapterText, Contents, SourceNote } from "./BookPages";

// The book's pages (board AuthorPage3, Josef 2026-12-09).
const chapters = [1, 2, 3].map((n) => ({
  id: `c${n}`,
  title: `Chapter title ${n}`,
  contents_line: `Line ${n}`,
}));

describe("AuthorPlate", () => {
  it("shows the author, the CWRU line with its tick, the summary and the topics", () => {
    const { container } = render(
      <AuthorPlate
        author="Ada Lovelace"
        cwru={{ line: "Mathematics · 1835", verified: true }}
        summary="Notes on the engine."
        topics={["Engines", "Notes"]}
      />,
    );
    expect(screen.getByRole("heading", { level: 2, name: "Ada Lovelace" })).toBeTruthy();
    expect(screen.getByText("Mathematics · 1835")).toBeTruthy();
    expect(container.querySelector(".bp-tick")).toBeTruthy();
    expect(screen.getByText("Notes on the engine.")).toBeTruthy();
    expect(screen.getByRole("heading", { level: 3, name: "Ask me about" })).toBeTruthy();
    // Chips are words, not buttons.
    expect(
      within(screen.getByRole("list"))
        .getAllByRole("listitem")
        .map((li) => li.textContent),
    ).toEqual(["Engines", "Notes"]);
    expect(screen.queryByRole("button")).toBeNull();
    expect(container.querySelector(".bp-sun path")?.getAttribute("d")?.length).toBeGreaterThan(100);
  });

  it("closes up without topics, a CWRU line or a tick", () => {
    const { container } = render(
      <AuthorPlate author="Ada Lovelace" cwru={{ line: "Mathematics", verified: false }} />,
    );
    expect(screen.queryByText("Ask me about")).toBeNull();
    expect(container.querySelector(".bp-tick")).toBeNull();
    render(<AuthorPlate author="Grace Hopper" cwru={null} topics={[]} />);
    expect(container.parentElement?.querySelectorAll(".bp-cwru")).toHaveLength(1);
  });

  it("steps a long name down a size", () => {
    render(<AuthorPlate author="Bartholomew Montgomery-Fitzwilliam" />);
    expect(screen.getByRole("heading").className).toContain("bp-name-long");
  });

  it("says a state in the plate instead of the author", () => {
    render(<AuthorPlate author="Ada" state={<p>Opening the book…</p>} />);
    expect(screen.getByText("Opening the book…")).toBeTruthy();
    expect(screen.queryByText("The author")).toBeNull();
  });
});

describe("Contents", () => {
  it("is one button per chapter, title to number, with its summary line", () => {
    const opened: number[] = [];
    render(<Contents chapters={chapters} onOpen={(n) => opened.push(n)} />);
    fireEvent.click(screen.getByRole("button", { name: "Chapter title 2" }));
    expect(opened).toEqual([2]);
    expect(screen.getAllByText(/^Line \d$/)).toHaveLength(3);
  });

  it("drops the summaries past five chapters, and leaves out a missing one", () => {
    const six = Array.from({ length: 6 }, (_, i) => ({
      id: `s${i}`,
      title: `T${i}`,
      contents_line: `L${i}`,
    }));
    const { unmount } = render(<Contents chapters={six} onOpen={() => {}} />);
    expect(screen.queryByText(/^L\d$/)).toBeNull();
    unmount();
    render(<Contents chapters={[{ id: "a", title: "A", contents_line: null }]} onOpen={() => {}} />);
    expect(document.querySelector(".bp-line")).toBeNull();
  });

  it("beside a chapter, marks the current one and gives only it a summary", () => {
    render(<Contents chapters={chapters} current={2} onOpen={() => {}} />);
    const current = screen.getByRole("button", { name: "Chapter title 2" }).closest("li");
    expect(current?.getAttribute("aria-current")).toBe("page");
    expect(screen.getAllByText(/^Line \d$/).map((line) => line.textContent)).toEqual(["Line 2"]);
  });
});

describe("ChapterText", () => {
  it("keeps the author's paragraphs", () => {
    const { container } = render(<ChapterText text={"First.\n\nSecond.\nThird."} />);
    expect([...container.querySelectorAll("p")].map((p) => p.textContent)).toEqual([
      "First.",
      "Second.",
      "Third.",
    ]);
  });
});

describe("SourceNote", () => {
  it("prints the parts in order and links the ones with a url", () => {
    render(
      <SourceNote
        parts={[
          { text: "Written from Emily’s 2024 interview with ", url: null },
          { text: "Case Alumnus", url: "https://example.com/a" },
          { text: ".", url: null },
        ]}
      />,
    );
    expect(screen.getByRole("link", { name: "Case Alumnus" }).getAttribute("href")).toBe(
      "https://example.com/a",
    );
    expect(screen.getByText(/Written from Emily’s 2024 interview with/).closest("p")?.textContent).toBe(
      "Written from Emily’s 2024 interview with Case Alumnus.",
    );
  });
});
