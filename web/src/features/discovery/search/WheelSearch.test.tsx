import { act, render, screen } from "@testing-library/react";
import { createRef } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { BookCard } from "../BookReader";
import type { useLibrarianSearch } from "./useLibrarianSearch";
import { WheelSearch } from "./WheelSearch";

type Search = ReturnType<typeof useLibrarianSearch>;

const book = (id: string, title: string): BookCard =>
  ({
    id,
    title,
    author_name: `Author ${id}`,
    cover_style: "cover-1",
    design: null,
    blurb: `About ${title}.`,
    unclaimed: false,
  }) as BookCard;

const CATALOG = [
  book("b0", "The Front Book"),
  book("b1", "Second Book"),
  book("b2", "The Matched Book"),
  book("b3", "Fourth Book"),
];

function searchAt(state: Partial<Search>): Search {
  return {
    text: "",
    setText: vi.fn(),
    submit: vi.fn(),
    tokens: [],
    addThread: vi.fn(),
    answer: vi.fn(),
    dismissQuestion: vi.fn(),
    removeToken: vi.fn(),
    reset: vi.fn(),
    phase: "typing",
    looking: false,
    matched: [],
    threads: [],
    open: false,
    pending: false,
    favoured: [],
    question: null,
    picks: [],
    heading: "",
    tries: [],
    resting: false,
    ...state,
  } as Search;
}

function Wheel({ search }: { search: Search }) {
  return <WheelSearch search={search} catalog={CATALOG} fieldMark={createRef()} onOpen={vi.fn()} away />;
}

const settle = async (ms: number) => {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(ms);
  });
};

beforeEach(() => {
  vi.useFakeTimers();
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      disconnect() {}
    },
  );
  // The prompt's examples, as the server sends them: each one already finds a book.
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response(JSON.stringify({ examples: ["grant writing", "taking a year off"] }))),
  );
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("search while the Librarian is away (Josef, 2026-12-08)", () => {
  it("keeps the opening line as it is", async () => {
    render(<Wheel search={searchAt({})} />);
    await settle(4000);
    expect(screen.getByText("What are you trying to figure out?")).toBeTruthy();
  });

  it("with nothing found, shows the example chips under the dozing spectacles, with no line", async () => {
    const typed = { text: "zzqxv", open: true, matched: ["b0", "b1"] };
    const { rerender } = render(<Wheel search={searchAt(typed)} />);
    await settle(1000);
    rerender(<Wheel search={searchAt({ ...typed, open: false, matched: [], phase: "reading" })} />);
    await settle(100);
    rerender(<Wheel search={searchAt({ ...typed, open: false, matched: [], phase: "away" })} />);
    await settle(3000);
    expect(screen.getByRole("button", { name: "grant writing" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "taking a year off" })).toBeTruthy();
    expect(screen.queryByText(/Nothing on the shelf/)).toBeNull();
    expect(document.querySelector(".sw-nothing .sw-say")).toBeNull();
    // No book comes up: the wheel's front book was the unfinished word's, not the search's.
    expect(screen.queryByRole("article")).toBeNull();
  });

  it("with a match, brings up the search's own best, never the wheel's front book", async () => {
    const typed = { text: "yogurt", matched: ["b0", "b1"] };
    const { rerender } = render(<Wheel search={searchAt(typed)} />);
    await settle(1000);
    rerender(<Wheel search={searchAt({ ...typed, matched: ["b2"], phase: "reading" })} />);
    await settle(100);
    rerender(<Wheel search={searchAt({ ...typed, matched: ["b2"], phase: "away" })} />);
    await settle(3000);
    expect(screen.getByRole("article", { name: "The Matched Book, by Author b2" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "grant writing" })).toBeNull();
  });
});
