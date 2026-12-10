import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { fakeAuth, signedIn } from "../../test/fakeAuth";
import { BookReader } from "./BookReader";
import { forgetLoadedBooks } from "./bookPreload";
import { ShelfPage } from "./ShelfPage";
import { forgetShelf } from "./useShelf";

vi.mock("../auth/AuthProvider", async (original) => ({
  ...(await original<typeof import("../auth/AuthProvider")>()),
  useAuth: () => fakeAuth.value,
}));

const api = vi.hoisted(() => ({ GET: vi.fn() }));
vi.mock("../../api/client", () => ({ api }));
vi.mock("../book/SparkButton", () => ({ SparkButton: () => <button type="button">Save a spark</button> }));

const book = {
  id: "night-shift",
  title: "The Night Shift Knows",
  author_name: "Maya Okafor",
  blurb: "What a hospital looks like from the people who keep it running at 3 a.m.",
  chapters: [
    { id: "c1", title: "Handoffs are where things break", text: "Most mistakes begin between shifts." },
    { id: "c2", title: "Charge nurses run the hospital", text: "Who decides which bed a patient gets." },
  ],
  can_check_out: true,
};

function response(data: unknown, status = 200) {
  return { data, response: { status, ok: status < 400 } };
}

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/" element={<ShelfPage />} />
        <Route path="/books/:bookId" element={<ShelfPage />} />
        <Route path="/checkouts/new/:bookId" element={<p>Checkout form</p>} />
        <Route path="/my-book" element={<p>My book page</p>} />
      </Routes>
    </MemoryRouter>,
  );
}

beforeEach(() => {
  signedIn();
  vi.resetAllMocks();
  // A phone: the reader is a page at a time over the whole screen.
  vi.stubGlobal(
    "matchMedia",
    (query: string) =>
      ({
        matches: query === "(max-width: 719px)",
        media: query,
        addEventListener() {},
        removeEventListener() {},
      }) as unknown as MediaQueryList,
  );
  for (const method of ["showModal", "show", "close"] as const)
    Object.defineProperty(HTMLDialogElement.prototype, method, {
      configurable: true,
      writable: true,
      value(this: HTMLDialogElement) {
        if (method !== "close") this.setAttribute("open", "");
        else this.removeAttribute("open");
      },
    });
  api.GET.mockImplementation(async (path: string) => {
    if (path === "/books") return response({ books: [book], next: null });
    if (path === "/books/{book_id}") return response(book);
    if (path === "/books/me") return response(null);
    if (path === "/discovery/recommendation")
      return response({ state: "create_book", book: null, reason: null });
    if (path === "/checkouts") return response({ reading: [], lending: [] });
    if (path === "/books/bookmarks") return response({ books: [] });
    throw new Error(`Unexpected path ${path}`);
  });
});
afterEach(() => {
  cleanup();
  forgetLoadedBooks();
  forgetShelf();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("The book on a phone", () => {
  it("opens to the author's page with the check-out button floating over it", async () => {
    renderAt(`/books/${book.id}`);
    const dialog = await screen.findByRole("dialog", { name: book.title });
    const reader = within(dialog);
    expect(reader.getByRole("heading", { level: 1, name: book.title })).toBeTruthy();
    expect(reader.getByRole("button", { name: "Close the book" })).toBeTruthy();
    const ask = await reader.findByRole("link", { name: "Ask to check out" });
    expect(ask.getAttribute("href")).toBe(`/checkouts/new/${book.id}`);
    // The author, the contents and two chapters; no back cover (board AuthorPage3).
    expect(reader.getByRole("heading", { level: 2, name: book.author_name })).toBeTruthy();
    expect(dialog.querySelectorAll(".pr-marks i")).toHaveLength(4);
  });

  it("offers a book that can't be checked out only its Wishlist, no Ask to check out", async () => {
    const sample = { ...book, unclaimed: false, can_check_out: false };
    const original = api.GET.getMockImplementation();
    api.GET.mockImplementation(async (path: string) =>
      path === "/books/{book_id}" ? response(sample) : original?.(path),
    );
    renderAt(`/books/${book.id}`);
    const dialog = await screen.findByRole("dialog", { name: book.title });
    // No Ask to check out at all, disabled or not: the Wishlist alone, with its word (Josef, 2026-12-09).
    const wish = await within(dialog).findByRole("button", { name: "Wishlist" });
    expect(wish.getAttribute("aria-pressed")).toBe("false");
    expect(wish.textContent).toContain("Wishlist");
    expect(within(dialog).queryByRole("button", { name: "Ask to check out" })).toBeNull();
    expect(within(dialog).queryByRole("link", { name: "Ask to check out" })).toBeNull();
  });

  it("goes to a chapter from the contents, and on to the next with the arrow key", async () => {
    renderAt(`/books/${book.id}`);
    const dialog = await screen.findByRole("dialog", { name: book.title });
    fireEvent.click(await within(dialog).findByRole("button", { name: "Contents" }));
    const contents = await within(dialog).findByRole("region", { name: "Contents" });
    fireEvent.click(within(contents).getByRole("button", { name: /Handoffs are where things break/ }));
    const chapter = await within(dialog).findByRole("region", { name: "Chapter 1" });
    expect(within(chapter).getByText("Most mistakes begin between shifts.")).toBeTruthy();
    // No Next line at a chapter's end: the next is a swipe or a key away.
    expect(within(chapter).queryByRole("button")).toBeNull();
    fireEvent.keyDown(dialog, { key: "ArrowRight" });
    await waitFor(() =>
      expect(within(dialog).getByRole("region", { name: "Chapter 2" }).hasAttribute("inert")).toBe(false),
    );
    // Only the page in view can be reached.
    expect(chapter.hasAttribute("inert")).toBe(true);
  });

  it("turns with the arrow keys and ends on the last chapter", async () => {
    renderAt(`/books/${book.id}`);
    const dialog = await screen.findByRole("dialog", { name: book.title });
    await waitFor(() => expect(dialog.querySelectorAll(".pr-marks i")).toHaveLength(4));
    for (let turn = 0; turn < 6; turn++) fireEvent.keyDown(dialog, { key: "ArrowRight" });
    await waitFor(() => expect(dialog.textContent).toContain("Chapter 2, page 4 of 4"));
  });

  it("closes with Escape and unlocks the shelf", async () => {
    renderAt(`/books/${book.id}`);
    const dialog = await screen.findByRole("dialog", { name: book.title });
    expect(document.documentElement.style.overflow).toBe("hidden");
    fireEvent(dialog, new Event("cancel", { bubbles: false, cancelable: true }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(document.documentElement.style.overflow).not.toBe("hidden");
  });

  it("offers My book on the member's own book", async () => {
    api.GET.mockImplementation(async (path: string) => {
      if (path === "/books/me") return response({ id: book.id });
      if (path === "/books/{book_id}") return response(book);
      if (path === "/books") return response({ books: [book], next: null });
      if (path === "/checkouts") return response({ reading: [], lending: [] });
      return response({ state: "create_book", book: null, reason: null });
    });
    renderAt(`/books/${book.id}`);
    const dialog = await screen.findByRole("dialog", { name: book.title });
    expect((await within(dialog).findByRole("link", { name: "My book" })).getAttribute("href")).toBe(
      "/my-book",
    );
    expect(within(dialog).queryByRole("link", { name: "Ask to check out" })).toBeNull();
  });
});

describe("A book opened at a quoted chapter", () => {
  function openAtSecondChapter() {
    render(
      <MemoryRouter>
        <BookReader bookId={book.id} chapter="c2" onDismiss={() => undefined} />
      </MemoryRouter>,
    );
  }

  it("opens on that chapter's page on a phone", async () => {
    openAtSecondChapter();
    const dialog = await screen.findByRole("dialog", { name: book.title });
    await waitFor(() =>
      expect(within(dialog).getByRole("region", { name: "Chapter 2" }).hasAttribute("inert")).toBe(false),
    );
  });

  it("opens on that chapter's spread on a wide screen", async () => {
    vi.stubGlobal(
      "matchMedia",
      (query: string) =>
        ({
          matches: false,
          media: query,
          addEventListener() {},
          removeEventListener() {},
        }) as unknown as MediaQueryList,
    );
    openAtSecondChapter();
    const dialog = await screen.findByRole("dialog", { name: book.title });
    expect(
      await within(dialog).findByRole("article", { name: "Charge nurses run the hospital" }),
    ).toBeTruthy();
  });
});
