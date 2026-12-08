import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { CheckOutPage, START_WAIT_MS } from "./CheckOutPage";
import { reading } from "./fixtures";
import { fakeApi } from "./testApi";

const api = vi.hoisted(() => ({}) as ReturnType<typeof import("./testApi").fakeApi>);
vi.mock("../../api/client", () => ({ api }));
vi.mock("../../ui/rig", () => ({ LibrarianRig: () => <span /> }));

const book = {
  id: "book-ingrid",
  title: "Check the slats first",
  author_name: "Ingrid Solberg",
  cover_style: "cover-1",
  design: null,
  blurb: null,
  unclaimed: false,
  chapters: [],
};

function setUp(open: unknown[] = [], extra: Partial<typeof book> = {}) {
  Object.assign(api, fakeApi());
  api.routes.GET["/books/{book_id}"] = { data: { ...book, ...extra } };
  api.routes.GET["/checkouts"] = { data: { reading: open, lending: [] } };
}

function renderPage() {
  render(
    <MemoryRouter initialEntries={["/checkouts/new/book-ingrid"]}>
      <Routes>
        <Route path="/checkouts/new/:bookId" element={<CheckOutPage />} />
        <Route path="/checkouts/:id" element={<p>The checkout</p>} />
      </Routes>
    </MemoryRouter>,
  );
}

afterEach(() => vi.useRealTimers());

describe("Starting a checkout", () => {
  it("offers the Librarian's start, then sends it and opens the checkout", async () => {
    setUp();
    api.routes.POST["/checkouts/start-note"] = {
      data: {
        note: "Your queue chapter read like our bake sale.",
        chapter_title: "Queues",
        from_your_book: false,
      },
    };
    api.routes.POST["/checkouts"] = { data: reading({ id: "new-one" }) };
    renderPage();
    expect(await screen.findByText("Tell Ingrid what you'd like to learn.")).toBeTruthy();
    const box = await screen.findByRole("textbox", { name: "Your note to Ingrid" });
    expect((box as HTMLTextAreaElement).value).toBe("Your queue chapter read like our bake sale.");
    fireEvent.change(box, { target: { value: "My own words." } });
    fireEvent.click(screen.getByRole("button", { name: "Ask to check out" }));
    expect(await screen.findByText("The checkout")).toBeTruthy();
    expect(api.POST).toHaveBeenCalledWith("/checkouts", {
      body: { book_id: "book-ingrid", card: "My own words." },
    });
  });

  it("asks for another start, avoiding the one shown", async () => {
    setUp();
    let count = 0;
    api.routes.POST["/checkouts/start-note"] = () => ({
      data: { note: `Start ${++count}`, chapter_title: null, from_your_book: false },
    });
    renderPage();
    await screen.findByDisplayValue(/Start \d/);
    const shown = (screen.getByRole("textbox") as HTMLTextAreaElement).value;
    fireEvent.click(screen.getByRole("button", { name: "Try another" }));
    await waitFor(() => expect((screen.getByRole("textbox") as HTMLTextAreaElement).value).not.toBe(shown));
    const last = api.POST.mock.calls.at(-1) as [string, { body: { avoid: string[] } }];
    expect(last[1].body.avoid).toContain(shown);
  });

  it("gives up on a start that doesn't come, and leaves the box to the reader", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: false });
    setUp();
    // A start that never comes.
    api.POST.mockImplementation(() => new Promise(() => undefined));
    renderPage();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(100);
    });
    expect(screen.getByText(/Writing you a start/)).toBeTruthy();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(START_WAIT_MS);
    });
    expect(screen.getByText("I couldn't write a start just now.")).toBeTruthy();
    expect(screen.getByRole("textbox", { name: "Your note to Ingrid" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Ask the Librarian for a start" })).toBeTruthy();
  });

  it("says when three checkouts are open", async () => {
    setUp([
      reading({ id: "a", book_id: "x" }),
      reading({ id: "b", book_id: "y", status: "accepted" }),
      reading({ id: "c", book_id: "z" }),
    ]);
    renderPage();
    expect(await screen.findByText("You have three checkouts open.")).toBeTruthy();
    expect(screen.getByRole("link", { name: "See my checkouts" })).toBeTruthy();
  });

  it("keeps an unclaimed book from being checked out", async () => {
    setUp([], { unclaimed: true });
    renderPage();
    expect(await screen.findByText("This book isn't available right now.")).toBeTruthy();
  });

  it("goes to the open checkout of this book instead of starting another", async () => {
    setUp([reading({ id: "already", book_id: "book-ingrid" })]);
    renderPage();
    expect(await screen.findByText("The checkout")).toBeTruthy();
  });
});
