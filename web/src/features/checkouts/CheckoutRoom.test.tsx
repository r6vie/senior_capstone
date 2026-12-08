import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { forgetDesigns } from "./bookDesigns";
import { CheckoutRoom } from "./CheckoutRoom";
import { inDays, lending, meeting, message, reading, thread } from "./fixtures";
import { fakeApi } from "./testApi";

const api = vi.hoisted(() => ({}) as ReturnType<typeof import("./testApi").fakeApi>);
vi.mock("../../api/client", () => ({ api }));
vi.mock("../auth/AuthProvider", () => ({
  useAuth: () => ({ user: { id: "u-bea", full_name: "Bea Okonkwo", email: "bea@example.org" } }),
}));
vi.mock("../../ui/rig", () => ({ LibrarianRig: () => <span /> }));

function setUp(lists: { reading?: unknown[]; lending?: unknown[] }, convo = thread(), meet: unknown = null) {
  Object.assign(api, fakeApi());
  api.routes.GET["/checkouts"] = {
    data: { reading: [], lending: [], your_turn: 0, their_turn: 0, ...lists },
  };
  api.routes.GET["/checkouts/past-meets"] = { data: [] };
  api.routes.GET["/messages/{checkout_id}"] = { data: convo };
  api.routes.GET["/meetings/{checkout_id}"] = meet
    ? { data: meet }
    : { status: 404, error: { detail: "Not found" } };
  api.routes.GET["/books/{book_id}"] = { data: { design: null } };
  api.routes.POST["/messages/{checkout_id}/read"] = { status: 204 };
}

function open(id = "c1") {
  render(
    <MemoryRouter initialEntries={[`/checkouts/${id}`]}>
      <Routes>
        <Route path="/checkouts/:checkoutId" element={<CheckoutRoom />} />
        <Route path="/checkouts/new/:bookId" element={<p>Start page</p>} />
        <Route path="/checkouts" element={<p>Index</p>} />
      </Routes>
    </MemoryRouter>,
  );
}

beforeEach(() => {
  forgetDesigns();
});

describe("the reader's checkout", () => {
  it("waits for an answer with the box open, and can be cancelled once asked", async () => {
    setUp({ reading: [reading()] }, thread([message()]));
    open();
    expect(await screen.findByText("Waiting for an answer")).toBeTruthy();
    expect(screen.getByText(/You asked on December 5/)).toBeTruthy();
    expect(screen.getByRole("textbox", { name: "Write to Ingrid" })).toBeTruthy();

    api.routes.POST["/checkouts/{checkout_id}/cancel"] = { status: 204 };
    fireEvent.click(screen.getByRole("button", { name: "More" }));
    fireEvent.click(screen.getByRole("menuitem", { name: "Cancel this checkout" }));
    // Asked once, in the box's place: no red, no dialog.
    expect(screen.getByText("Cancel your checkout of Check the slats first?")).toBeTruthy();
    expect(screen.queryByRole("textbox", { name: "Write to Ingrid" })).toBeNull();
    api.routes.GET["/checkouts"] = {
      data: {
        reading: [reading({ status: "cancelled", cancelled_by: "you", step: "closed", turn: null })],
        lending: [],
      },
    };
    fireEvent.click(screen.getByRole("button", { name: "Cancel the checkout" }));
    expect(await screen.findByText("You cancelled")).toBeTruthy();
    expect(api.POST).toHaveBeenCalledWith("/checkouts/{checkout_id}/cancel", {
      params: { path: { checkout_id: "c1" } },
      body: {},
    });
    // Check out again starts a new checkout of the same book.
    expect(screen.getByRole("link", { name: "Check out again" }).getAttribute("href")).toBe(
      "/checkouts/new/book-ingrid",
    );
  });

  it("picks a half-hour in the author's free time and confirms it", async () => {
    const free = [{ start: inDays(2, 10), end: inDays(2, 12) }];
    setUp(
      { reading: [reading({ status: "accepted", step: "pick_time", turn: "yours" })] },
      thread([message()]),
      meeting({ their_free_time: free }),
    );
    open();
    expect(await screen.findByText("Ingrid's free time")).toBeTruthy();
    const confirm = screen.getByRole("button", { name: "Pick a time" });
    expect((confirm as HTMLButtonElement).disabled).toBe(true);

    const slot = screen.getAllByRole("button", { name: /10:30 AM$/ })[0] as HTMLElement;
    fireEvent.click(slot);
    const go = screen.getByRole("button", { name: /^Confirm .* at 10:30$/ });
    expect(go.className).toContain("button-primary");

    api.routes.PUT["/meetings/{checkout_id}/pick"] = { data: meeting({ start: inDays(2, 10, 30) }) };
    fireEvent.click(go);
    await waitFor(() =>
      expect(api.PUT).toHaveBeenCalledWith("/meetings/{checkout_id}/pick", {
        params: { path: { checkout_id: "c1" } },
        body: { start: inDays(2, 10, 30) },
      }),
    );
  });

  it("says a half-hour was just taken, and takes it off the week", async () => {
    const free = [{ start: inDays(2, 10), end: inDays(2, 11) }];
    setUp(
      { reading: [reading({ status: "accepted", step: "pick_time", turn: "yours" })] },
      thread([message()]),
      meeting({ their_free_time: free }),
    );
    open();
    await screen.findByText("Ingrid's free time");
    fireEvent.click(screen.getAllByRole("button", { name: /10:00 AM$/ })[0] as HTMLElement);
    api.routes.PUT["/meetings/{checkout_id}/pick"] = {
      status: 409,
      error: { detail: "That time was just taken." },
    };
    fireEvent.click(screen.getByRole("button", { name: /^Confirm/ }));
    expect(await screen.findByText(/at 10:00 was just taken\./)).toBeTruthy();
    expect(screen.queryAllByRole("button", { name: /10:00 AM$/ })).toHaveLength(0);
    expect(screen.getByRole("button", { name: "Pick a time" })).toBeTruthy();
  });

  it("shows the confirmed time with the calendar file as the red step", async () => {
    const start = inDays(3, 16);
    setUp(
      { reading: [reading({ status: "accepted", step: "scheduled", turn: null, meeting_start: start })] },
      thread([message()]),
      meeting({ start, video_link: "https://meet.google.com/abc" }),
    );
    open();
    expect(await screen.findByText("4:00 to 4:30 PM")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Google Meet" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Add to my calendar" }).className).toContain("button-primary");
  });

  it("asks Did you meet? after the reading", async () => {
    setUp(
      {
        reading: [
          reading({
            status: "accepted",
            step: "did_you_meet",
            turn: "yours",
            meeting_start: inDays(-1),
            did_you_meet: { can_answer: true, my_answer: null },
          }),
        ],
      },
      thread([message()]),
      meeting({ start: inDays(-1) }),
    );
    api.routes.POST["/checkouts/{checkout_id}/met"] = { data: { can_answer: false, my_answer: "met" } };
    open();
    fireEvent.click(await screen.findByRole("button", { name: "Yes, we met" }));
    await waitFor(() =>
      expect(api.POST).toHaveBeenCalledWith("/checkouts/{checkout_id}/met", {
        params: { path: { checkout_id: "c1" } },
        body: { answer: "met" },
      }),
    );
  });

  it("words each line for its reader", async () => {
    setUp(
      { reading: [reading({ status: "accepted", step: "scheduled", turn: null })] },
      thread([
        message(),
        message({
          id: "n1",
          kind: "note",
          from_me: false,
          text: "Ingrid shared when they're free.",
          event: { kind: "free_time_shared", by_me: false, at: null },
        }),
        message({
          id: "n2",
          kind: "note",
          from_me: false,
          text: "Bea confirmed a time.",
          event: { kind: "time_confirmed", by_me: true, at: inDays(2, 16) },
        }),
      ]),
    );
    open();
    expect(await screen.findByText(/Ingrid said yes and shared some free time\./)).toBeTruthy();
    expect(screen.getByText(/You confirmed .* at 4:00 PM\./)).toBeTruthy();
  });

  it("keeps a message that didn't send, faded, with Try again", async () => {
    setUp({ reading: [reading()] }, thread([message()]));
    api.routes.POST["/messages/{checkout_id}"] = { status: 500, error: { detail: "No" } };
    open();
    const box = await screen.findByRole("textbox", { name: "Write to Ingrid" });
    fireEvent.change(box, { target: { value: "One more thing" } });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));
    expect(await screen.findByRole("button", { name: "Try again" })).toBeTruthy();
    expect(screen.getByText("One more thing").closest("[data-failed]")).toBeTruthy();
  });

  it("counts characters only near the limit", async () => {
    setUp({ reading: [reading()] }, thread([message()]));
    open();
    const box = await screen.findByRole("textbox", { name: "Write to Ingrid" });
    fireEvent.change(box, { target: { value: "a".repeat(899) } });
    expect(screen.queryByText(/\/ 1,000/)).toBeNull();
    fireEvent.change(box, { target: { value: "a".repeat(968) } });
    expect(screen.getByText("968 / 1,000")).toBeTruthy();
  });
});

describe("the author's checkout", () => {
  it("shows the request, then says yes with the painted free time", async () => {
    setUp(
      { lending: [lending()] },
      thread(
        [
          message({ from_me: false, sender_name: "Theo Lindqvist", text: "How do you plan twelve minutes?" }),
          message({
            id: "m2",
            kind: "message",
            from_me: false,
            sender_name: "Theo Lindqvist",
            text: "Afternoons only.",
          }),
        ],
        { can_write: false },
      ),
    );
    open("c2");
    expect(await screen.findByText("Theo Lindqvist asks for your book.")).toBeTruthy();
    expect(screen.getByText("“Afternoons only.”")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Read Theo's book" })).toBeTruthy();
    const yes = screen.getByRole("button", { name: "Say yes and send these" });
    expect((yes as HTMLButtonElement).disabled).toBe(true);

    // The keyboard paints a half-hour at a time.
    const cell = screen.getAllByRole("button", { name: /, 2:00 PM$/ }).at(-1) as HTMLElement;
    fireEvent.click(cell, { detail: 0 });
    expect(cell.getAttribute("aria-pressed")).toBe("true");

    api.routes.POST["/checkouts/{checkout_id}/accept"] = { data: lending({ status: "accepted" }) };
    api.routes.PUT["/meetings/{checkout_id}/free-time"] = { data: meeting() };
    fireEvent.click(yes);
    await waitFor(() => expect(api.PUT).toHaveBeenCalled());
    const [, options] = api.PUT.mock.calls[0] as [string, { body: { stretches: unknown[] } }];
    expect(options.body.stretches).toHaveLength(1);
    expect(api.POST).toHaveBeenCalledWith("/checkouts/{checkout_id}/accept", {
      params: { path: { checkout_id: "c2" } },
    });
  });

  it("declines after asking once", async () => {
    setUp({ lending: [lending()] }, thread([], { can_write: false }));
    api.routes.POST["/checkouts/{checkout_id}/decline"] = { status: 204 };
    open("c2");
    fireEvent.click(await screen.findByRole("button", { name: "Decline" }));
    expect(screen.getByText("Decline Theo's checkout?")).toBeTruthy();
    const foot = screen.getByText("Decline Theo's checkout?").parentElement as HTMLElement;
    fireEvent.click(within(foot).getByRole("button", { name: "Decline" }));
    await waitFor(() =>
      expect(api.POST).toHaveBeenCalledWith("/checkouts/{checkout_id}/decline", {
        params: { path: { checkout_id: "c2" } },
      }),
    );
  });

  it("reports a problem to the team, with block for authors", async () => {
    setUp(
      { lending: [lending({ status: "accepted", step: "shared_times", turn: "theirs" })] },
      thread([message({ from_me: false, sender_name: "Theo Lindqvist" })]),
      meeting(),
    );
    api.routes.POST["/checkouts/{checkout_id}/report"] = { status: 204 };
    open("c2");
    fireEvent.click(await screen.findByRole("button", { name: "More" }));
    fireEvent.click(screen.getByRole("menuitem", { name: "Report a problem" }));
    const dialog = screen.getByRole("dialog", { name: "Report a problem" });
    fireEvent.click(within(dialog).getByLabelText("Theo is selling something"));
    fireEvent.click(within(dialog).getByLabelText("Don't let Theo check out my book again"));
    fireEvent.click(within(dialog).getByRole("button", { name: "Send the report" }));
    expect(await screen.findByText(/we'll write to you at bea@example.org/)).toBeTruthy();
    expect(api.POST).toHaveBeenCalledWith("/checkouts/{checkout_id}/report", {
      params: { path: { checkout_id: "c2" } },
      body: { reason: "Theo is selling something", details: null, cancel: false, block: true },
    });
  });
});

it("says so when the checkout isn't there", async () => {
  setUp({});
  open("gone");
  expect(await screen.findByText("This checkout isn't here any more.")).toBeTruthy();
});
