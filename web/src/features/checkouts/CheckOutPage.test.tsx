import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fakeAuth, signedIn } from "../../test/fakeAuth";
import { forgetSearchSeed, rememberSearchSeed } from "../discovery/searchSeed";
import { CheckOutPage } from "./CheckOutPage";

vi.mock("../auth/AuthProvider", async (original) => ({
  ...(await original<typeof import("../auth/AuthProvider")>()),
  useAuth: () => fakeAuth.value,
}));

const api = vi.hoisted(() => ({ GET: vi.fn(), POST: vi.fn() }));
vi.mock("../../api/client", () => ({ api }));

const book = {
  id: "b1",
  title: "Small Town, Big Contracts",
  author_name: "Ana Diaz",
  cover_style: "cover-1",
  blurb: "How I won my first contract.",
  chapters: [],
};

function renderPage() {
  render(
    <MemoryRouter initialEntries={["/checkouts/new/b1"]}>
      <Routes>
        <Route path="/checkouts/new/:bookId" element={<CheckOutPage />} />
        <Route path="/checkouts" element={<p>Checkouts list</p>} />
      </Routes>
    </MemoryRouter>,
  );
}

beforeEach(() => {
  signedIn();
  vi.resetAllMocks();
  api.GET.mockResolvedValue({ data: book });
});

describe("CheckOutPage", () => {
  it("sends the reader card and shows it as sent", async () => {
    api.POST.mockResolvedValue({
      data: { book_title: book.title, card: "Hi Ana!" },
      response: { status: 201 },
    });
    renderPage();
    expect(await screen.findByRole("heading", { name: book.title })).toBeTruthy();
    expect(api.GET).toHaveBeenCalledWith("/books/{book_id}", { params: { path: { book_id: "b1" } } });

    fireEvent.change(screen.getByLabelText("Your note to Ana"), { target: { value: "  Hi Ana!  " } });
    fireEvent.click(screen.getByRole("button", { name: "Ask to check out" }));

    expect(api.POST).toHaveBeenCalledWith("/checkouts", { body: { book_id: "b1", card: "Hi Ana!" } });
    expect((await screen.findByRole("status")).textContent).toContain("Sent. Ana has a week to answer.");
    expect(screen.getByText("Hi Ana!")).toBeTruthy();
  });

  it("holds Ask until the card has words, and counts near the limit without cutting a paste", async () => {
    renderPage();
    const ask = (await screen.findByRole("button", { name: "Ask to check out" })) as HTMLButtonElement;
    expect(ask.disabled).toBe(true);
    const card = screen.getByLabelText("Your note to Ana");
    fireEvent.change(card, { target: { value: "Hi" } });
    expect(ask.disabled).toBe(false);
    expect(screen.queryByText(/\/ 1000/)).toBeNull();
    fireEvent.change(card, { target: { value: "x".repeat(1003) } });
    expect((card as HTMLTextAreaElement).value).toHaveLength(1003);
    expect(screen.getByText("Too long · 1003 / 1000")).toBeTruthy();
    expect(ask.disabled).toBe(true);
    expect(api.POST).not.toHaveBeenCalled();
  });

  it("helps write the card from one answer, with the search that found the book", async () => {
    rememberSearchSeed("b1", "leaving medicine for research");
    api.POST.mockImplementation(async (path: string) =>
      path === "/checkouts/card/question"
        ? { data: { question: "What are you studying?" }, response: { status: 200 } }
        : { data: { card: "I'm in biology and leaning toward research." }, response: { status: 200 } },
    );
    renderPage();
    fireEvent.click(await screen.findByRole("button", { name: "Help me write it" }));
    expect(api.POST).toHaveBeenCalledWith("/checkouts/card/question", { body: { book_id: "b1" } });
    const answer = await screen.findByLabelText("What are you studying?");
    expect(document.activeElement).toBe(answer);
    expect((screen.getByRole("button", { name: "Ask to check out" }) as HTMLButtonElement).disabled).toBe(
      true,
    );
    fireEvent.change(answer, { target: { value: "  bio, maybe research  " } });
    fireEvent.click(screen.getByRole("button", { name: "Write my card" }));
    expect(screen.getByRole("button", { name: "Writing…" })).toBeTruthy();
    expect(api.POST).toHaveBeenCalledWith("/checkouts/card/draft", {
      body: { book_id: "b1", answer: "bio, maybe research", seed: "leaving medicine for research" },
    });
    expect(((await screen.findByLabelText("Your note to Ana")) as HTMLTextAreaElement).value).toBe(
      "I'm in biology and leaning toward research.",
    );
    // A draft they don't like can be asked for again.
    expect(screen.getByRole("button", { name: "Ask me again" })).toBeTruthy();
    forgetSearchSeed("b1");
  });

  it("says a book off the shelf isn't available", async () => {
    api.GET.mockResolvedValue({
      error: { detail: "This book isn't on the shelf." },
      response: { status: 404 },
    });
    renderPage();
    expect(await screen.findByText("This book isn't available right now.")).toBeTruthy();
  });

  it("says a book whose author hasn't joined isn't available, before a card is written", async () => {
    api.GET.mockResolvedValue({ data: { ...book, unclaimed: true } });
    renderPage();
    expect(await screen.findByText("This book isn't available right now.")).toBeTruthy();
    expect(screen.queryByRole("textbox")).toBeNull();
  });

  it("offers to try again when the book couldn't be loaded, instead of calling it unavailable", async () => {
    api.GET.mockResolvedValueOnce({ error: { detail: "Unavailable" }, response: { status: 503 } });
    renderPage();
    expect((await screen.findByRole("alert")).textContent).toContain("couldn't load this book");
    expect(screen.queryByText("This book isn't available right now.")).toBeNull();
    api.GET.mockRejectedValueOnce(new TypeError("Failed to fetch"));
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect((await screen.findByRole("alert")).textContent).toContain("couldn't load this book");
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByLabelText(/Your note to/)).toBeTruthy();
  });

  it("keeps the note and frees the button when the connection drops on sending", async () => {
    renderPage();
    const box = await screen.findByLabelText(/Your note to/);
    fireEvent.change(box, { target: { value: "Hi there" } });
    api.POST.mockRejectedValueOnce(new TypeError("Failed to fetch"));
    fireEvent.click(screen.getByRole("button", { name: "Ask to check out" }));
    expect((await screen.findByRole("alert")).textContent).toContain("couldn't reach Trove");
    expect((box as HTMLTextAreaElement).value).toBe("Hi there");
    expect((screen.getByRole("button", { name: "Ask to check out" }) as HTMLButtonElement).disabled).toBe(
      false,
    );
  });
});
