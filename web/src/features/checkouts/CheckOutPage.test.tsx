import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { STATUS_EVERY_MS } from "../../api/status";
import { CheckOutPage } from "./CheckOutPage";
import { reading } from "./fixtures";
import { START_WAIT_MS } from "./Start";
import { fakeApi } from "./testApi";

const api = vi.hoisted(() => ({}) as ReturnType<typeof import("./testApi").fakeApi>);
vi.mock("../../api/client", () => ({ api }));
vi.mock("../../ui/rig", () => ({
  LibrarianRig: ({ expression }: { expression: string }) => <span data-expression={expression} />,
}));

const book = {
  id: "book-ingrid",
  title: "Check the slats first",
  author_name: "Ingrid Solberg",
  cover_style: "cover-1",
  design: null,
  blurb: null,
  unclaimed: false,
  can_check_out: true,
  chapters: [],
};

type Opening = { checkout_id: string | null; open: boolean; refused: "too_many" | "unavailable" | null };

function setUp(opening: Partial<Opening> = {}, extra: Partial<typeof book> = {}) {
  Object.assign(api, fakeApi());
  api.routes.GET["/books/{book_id}"] = { data: { ...book, ...extra } };
  api.routes.GET["/checkouts/for-book/{book_id}"] = {
    data: { checkout_id: null, open: false, refused: null, ...opening },
  };
}

function renderPage() {
  render(
    <MemoryRouter initialEntries={["/checkouts/new/book-ingrid"]}>
      <Routes>
        <Route path="/checkouts/new/:bookId" element={<CheckOutPage />} />
        <Route path="/checkouts/:id" element={<Where />} />
      </Routes>
    </MemoryRouter>,
  );
}

function Where() {
  const location = useLocation();
  return <p>The checkout {location.pathname + location.search}</p>;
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
        from_last_time: false,
      },
    };
    api.routes.POST["/checkouts"] = { data: reading({ id: "new-one" }) };
    renderPage();
    expect(await screen.findByText("Tell Ingrid what you’d like to learn.")).toBeTruthy();
    // The start writes itself in, a few words at a time.
    const box = await screen.findByDisplayValue("Your queue chapter read like our bake sale.");
    expect(screen.queryByRole("button", { name: "Try another" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Ask the Librarian for a start" })).toBeNull();
    fireEvent.change(box, { target: { value: "My own words." } });
    // S3: once it's the reader's own, the Librarian can be asked again.
    expect(screen.getByRole("button", { name: "Ask the Librarian for a start" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Ask to check out" }));
    expect(await screen.findByText("The checkout /checkouts/new-one")).toBeTruthy();
    expect(api.POST).toHaveBeenCalledWith("/checkouts", {
      body: { book_id: "book-ingrid", card: "My own words." },
    });
  });

  it("asks the Librarian again for a fresh start, avoiding the one shown", async () => {
    setUp();
    let count = 0;
    api.routes.POST["/checkouts/start-note"] = () => ({
      data: { note: `Start ${++count}`, chapter_title: null, from_your_book: false, from_last_time: false },
    });
    renderPage();
    const box = await screen.findByDisplayValue("Start 1");
    fireEvent.change(box, { target: { value: "Start 1, and mine" } });
    fireEvent.click(screen.getByRole("button", { name: "Ask the Librarian for a start" }));
    expect(await screen.findByDisplayValue("Start 2")).toBeTruthy();
    const last = api.POST.mock.calls.at(-1) as [string, { body: { avoid: string[] } }];
    expect(last[1].body.avoid).toEqual(["Start 1"]);
  });

  it("says when the start drew on the last talk", async () => {
    setUp();
    api.routes.POST["/checkouts/start-note"] = {
      data: { note: "The till, next.", chapter_title: "Queues", from_your_book: false, from_last_time: true },
    };
    renderPage();
    expect(
      await screen.findByText("I’ve started one from your last talk and Ingrid’s chapters."),
    ).toBeTruthy();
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
    expect(screen.getByText("I couldn’t write a start just now.")).toBeTruthy();
    expect(screen.getByRole("textbox", { name: "Your note to Ingrid" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Ask the Librarian for a start" })).toBeTruthy();
  });

  it("dozes while the Librarian is away, and offers the start again only once it's back", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: false });
    setUp();
    let librarian = "away";
    api.routes.POST["/checkouts/start-note"] = {
      status: 503,
      error: { code: "ai_unavailable", detail: "The Librarian is away." },
    };
    api.routes.GET["/status"] = () => ({ data: { librarian } });
    renderPage();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(100);
    });
    // The away language: the one pair of spectacles dozes, and no line takes the failure's place.
    expect(document.querySelector("[data-expression='rest']")).toBeTruthy();
    expect(document.querySelectorAll("[data-expression]")).toHaveLength(1);
    expect(screen.queryByText("I couldn’t write a start just now.")).toBeNull();
    expect(screen.queryByRole("button", { name: "Ask the Librarian for a start" })).toBeNull();
    // Writing their own stays open, and doesn't bring the Librarian back.
    const box = screen.getByRole("textbox", { name: "Your note to Ingrid" });
    fireEvent.change(box, { target: { value: "My own words." } });
    expect(screen.queryByRole("button", { name: "Ask the Librarian for a start" })).toBeNull();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(STATUS_EVERY_MS);
    });
    expect(screen.queryByRole("button", { name: "Ask the Librarian for a start" })).toBeNull();
    librarian = "ok";
    await act(async () => {
      await vi.advanceTimersByTimeAsync(STATUS_EVERY_MS);
    });
    expect(screen.getByRole("button", { name: "Ask the Librarian for a start" })).toBeTruthy();
    expect(document.querySelector("[data-expression='rest']")).toBeNull();
    // Back, but not asked again on its own: the reader's words stay.
    expect(api.POST.mock.calls.filter(([path]) => path === "/checkouts/start-note")).toHaveLength(1);
    expect(screen.getByDisplayValue("My own words.")).toBeTruthy();
  });

  it("keeps the ordinary failure's line and Ask again when the start fails for another reason", async () => {
    setUp();
    api.routes.POST["/checkouts/start-note"] = { status: 502, error: { detail: "Bad gateway" } };
    renderPage();
    expect(await screen.findByText("I couldn’t write a start just now.")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Ask the Librarian for a start" })).toBeTruthy();
    expect(document.querySelector("[data-expression='rest']")).toBeNull();
  });

  it("says when three checkouts are open", async () => {
    setUp({ refused: "too_many" });
    renderPage();
    expect(await screen.findByText("You have three checkouts open.")).toBeTruthy();
    expect(screen.getByRole("link", { name: "See my checkouts" })).toBeTruthy();
  });

  it("keeps an unclaimed book from being checked out", async () => {
    Object.assign(api, fakeApi());
    api.routes.GET["/books/{book_id}"] = { data: { ...book, unclaimed: true, can_check_out: false } };
    api.routes.GET["/checkouts/for-book/{book_id}"] = { status: 409, error: { detail: "Not yet." } };
    renderPage();
    expect(await screen.findByText("This book isn’t available right now.")).toBeTruthy();
    await waitFor(() => expect(document.title).toBe(`${book.title} · Trove`));
  });

  it("shows S6 when the start is refused because the book can't be checked out", async () => {
    setUp();
    api.routes.POST["/checkouts/start-note"] = {
      status: 409,
      error: { detail: "This book can’t be checked out." },
    };
    renderPage();
    expect(await screen.findByText("This book isn’t available right now.")).toBeTruthy();
  });

  it("keeps a sample book from being checked out, on the book's own field", async () => {
    Object.assign(api, fakeApi());
    api.routes.GET["/books/{book_id}"] = { data: { ...book, can_check_out: false } };
    api.routes.GET["/checkouts/for-book/{book_id}"] = {
      data: { checkout_id: null, open: false, refused: null },
    };
    renderPage();
    expect(await screen.findByText("This book isn’t available right now.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Ask to check out" })).toBeNull();
  });

  it("shows the site's lost page for a book that isn't there", async () => {
    Object.assign(api, fakeApi());
    api.routes.GET["/books/{book_id}"] = { status: 404, error: { detail: "Not found" } };
    api.routes.GET["/checkouts/for-book/{book_id}"] = { status: 404, error: { detail: "Not found" } };
    renderPage();
    expect(
      await screen.findByRole("heading", { level: 1, name: "That page isn’t on the shelf." }),
    ).toBeTruthy();
  });

  it("goes to the open checkout of this book instead of starting another", async () => {
    setUp({ checkout_id: "already", open: true });
    renderPage();
    expect(await screen.findByText("The checkout /checkouts/already")).toBeTruthy();
  });

  it("starts a later checkout on the earlier one's page (F7)", async () => {
    setUp({ checkout_id: "earlier", open: false });
    renderPage();
    expect(await screen.findByText("The checkout /checkouts/earlier?again=1")).toBeTruthy();
  });
});
