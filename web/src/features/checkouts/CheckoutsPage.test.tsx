import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { forgetDesigns } from "./bookDesigns";
import { CheckoutsPage } from "./CheckoutsPage";
import { inDays, lending, reading } from "./fixtures";
import { PastMeetsPage } from "./PastMeetsPage";
import { fakeApi } from "./testApi";

const api = vi.hoisted(() => ({}) as ReturnType<typeof import("./testApi").fakeApi>);
vi.mock("../../api/client", () => ({ api }));
vi.mock("../auth/AuthProvider", () => ({
  useAuth: () => ({ user: { id: "me", full_name: "Ingrid Solberg" } }),
}));

const past = {
  checkout_id: "p1",
  book_title: "My book",
  you_were: "author",
  other_name: "Priya Raman",
  other_book: { id: "book-priya", title: "The night bakery", design: null },
  contact: null,
  met_on: "2026-11-20T15:00:00Z",
  did_you_meet: { can_answer: false, my_answer: "met" },
};

function setUp(mine: Record<string, unknown>, pastMeets: unknown[] = []) {
  Object.assign(api, fakeApi());
  api.routes.GET["/checkouts"] = { data: { reading: [], lending: [], your_turn: 0, their_turn: 0, ...mine } };
  api.routes.GET["/checkouts/past-meets"] = { data: pastMeets };
  api.routes.GET["/books/{book_id}"] = { data: { design: null } };
  api.routes.GET["/meetings/{checkout_id}"] = { status: 404, error: {} };
}

function renderPage(path = "/checkouts") {
  render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/checkouts" element={<CheckoutsPage />} />
        <Route path="/past-meets" element={<PastMeetsPage />} />
        <Route path="/checkouts/past-meets" element={<p>All past meets</p>} />
      </Routes>
    </MemoryRouter>,
  );
}

beforeEach(() => forgetDesigns());

describe("Checkouts", () => {
  it("has one empty state with the way to the shelf", async () => {
    setUp({});
    renderPage();
    expect(await screen.findByText("No checkouts yet.")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Browse the shelf" })).toBeTruthy();
    expect(screen.queryByText("Your turn")).toBeNull();
  });

  it("puts the next reading first, then your turn, their turn and closed, with no red", async () => {
    setUp({
      your_turn: 1,
      their_turn: 1,
      reading: [
        reading({ id: "asked" }),
        reading({
          id: "next",
          book_title: "What the night shift knows",
          author_name: "Maren Holt",
          status: "accepted",
          step: "scheduled",
          turn: null,
          meeting_start: inDays(2, 18),
        }),
        reading({
          id: "gone",
          status: "cancelled",
          step: "closed",
          turn: null,
          cancelled_by: "them",
          ended: "meeting_cancelled",
        }),
      ],
      lending: [lending()],
      next_reading: "next",
    });
    renderPage();
    expect(await screen.findByText("Next reading")).toBeTruthy();
    expect(screen.getByText("6:00 to 6:30 PM")).toBeTruthy();
    const chips = [...document.querySelectorAll(".ix-turn")].map((chip) => chip.textContent);
    expect(chips).toEqual(["Your turn", "Their turn", "Closed"]);
    expect(screen.getByText("Answer by Dec 12")).toBeTruthy();
    expect(screen.getByText("You asked on Dec 5.")).toBeTruthy();
    // The author cancelled, so the reader isn't told they did.
    expect(screen.getByText("Ingrid cancelled the meeting.")).toBeTruthy();
    expect(document.querySelector(".button-primary")).toBeNull();
    // The private figures, each hidden at 0.
    expect(screen.getByText("Your turn", { selector: ".ix-fig i" })).toBeTruthy();
  });

  it("never draws a closed checkout of your book as a new request", async () => {
    setUp({
      lending: [
        lending({
          status: "closed",
          step: "closed",
          turn: null,
          cancelled_by: "them",
          ended: "checkout_cancelled",
        }),
      ],
    });
    renderPage();
    expect(await screen.findByText("Theo cancelled the checkout.")).toBeTruthy();
    expect(screen.getByText("Closed", { selector: ".ix-turn" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: /Accept|Decline|Say yes/ })).toBeNull();
  });

  it("says once that a checkout closed when the other person left Trove", async () => {
    setUp({
      closed: [
        {
          id: "t1",
          book_title: "The quiet half of the orchestra",
          other_name: "Theo Lindqvist",
          you_were: "reader",
          closed_at: "2026-12-06T15:00:00Z",
        },
      ],
    });
    renderPage();
    expect(await screen.findByText("A checkout with Theo Lindqvist was closed.")).toBeTruthy();
  });

  it("ends with Past meets, both sides, and Show all", async () => {
    setUp({}, [past]);
    renderPage();
    expect(await screen.findByRole("heading", { name: "Past meets" })).toBeTruthy();
    // The name is on the cover; the month heads its shelf once.
    expect(screen.getByRole("link", { name: "Priya Raman, November 20" })).toBeTruthy();
    expect(screen.getAllByText("November")).toHaveLength(1);
    expect(screen.getByRole("link", { name: "Show all" }).getAttribute("href")).toBe("/checkouts/past-meets");
  });

  it("sends an old Past meets link to the whole list", async () => {
    setUp({});
    renderPage("/past-meets");
    expect(await screen.findByText("All past meets")).toBeTruthy();
  });
});
