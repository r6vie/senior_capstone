import { act, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AuthProvider, useAuth } from "./AuthProvider";
import { RequireAuth } from "./RequireAuth";

// Design review, 2026-12-08: a 503 during a reload of a checkout page landed on sign-in. Only a 401 signs a member
// out; a 5xx or a lost connection keeps the session and shows the matching error page with a retry.

const api = vi.hoisted(() => ({ GET: vi.fn(), POST: vi.fn(), PUT: vi.fn() }));
const session = vi.hoisted(() => ({ get: vi.fn(() => true), set: vi.fn(), clear: vi.fn() }));
vi.mock("../../api/client", () => ({ api, session, SESSION_ENDED: "trove:session-ended" }));
vi.mock("../../ui/rig", () => ({ LibrarianRig: () => <span /> }));

const MEMBER = { id: "u1", first_name: "Ada", time_zone: Intl.DateTimeFormat().resolvedOptions().timeZone };

function answer(status: number, data?: unknown, error?: unknown) {
  return { data, error, response: new Response(null, { status, headers: { "X-Request-Id": "req-7Q2X" } }) };
}

function Refresh() {
  const { refreshUser, user } = useAuth();
  return (
    <>
      <p>{user ? "the checkout page" : "nobody"}</p>
      <button type="button" onClick={() => void refreshUser()}>
        Refresh
      </button>
    </>
  );
}

function open(page = <p>the checkout page</p>) {
  render(
    <AuthProvider>
      <MemoryRouter initialEntries={["/checkouts/c1"]}>
        <Routes>
          <Route path="/checkouts/c1" element={<RequireAuth>{page}</RequireAuth>} />
          <Route path="/sign-in" element={<p>the sign-in form</p>} />
        </Routes>
      </MemoryRouter>
    </AuthProvider>,
  );
}

function Header() {
  const { user, unsure } = useAuth();
  return <p>{user ? `member ${user.first_name}` : unsure ? "unsure" : "visitor"}</p>;
}

function openPublic() {
  render(
    <AuthProvider>
      <Header />
    </AuthProvider>,
  );
}

describe("A failed account check that isn't a 401", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    api.PUT.mockResolvedValue(answer(200, {}));
  });

  it("shows Something broke with a retry for a 503, never sign-in, and keeps the session", async () => {
    api.GET.mockResolvedValueOnce(answer(503, undefined, { detail: "Something’s wrong on our side." }));
    open();
    expect((await screen.findByText("Something broke")).textContent).toBe("Something broke · Ref. 7Q2X");
    expect(screen.queryByText("the sign-in form")).toBeNull();
    expect(session.clear).not.toHaveBeenCalled();
    // Try again asks once more, and the page comes back.
    api.GET.mockResolvedValueOnce(answer(200, MEMBER));
    await act(async () => fireEvent.click(screen.getByRole("button", { name: "Try again" })));
    expect(await screen.findByText("the checkout page")).toBeTruthy();
    expect(screen.queryByText("the sign-in form")).toBeNull();
  });

  it("shows No connection for a network error, never sign-in", async () => {
    api.GET.mockRejectedValueOnce(new TypeError("Failed to fetch"));
    open();
    expect(await screen.findByText("No connection")).toBeTruthy();
    expect(screen.queryByText("the sign-in form")).toBeNull();
    expect(session.clear).not.toHaveBeenCalled();
  });

  it("keeps a signed-in member signed in when a later check fails", async () => {
    api.GET.mockResolvedValueOnce(answer(200, MEMBER));
    open(<Refresh />);
    expect(await screen.findByText("the checkout page")).toBeTruthy();
    for (const failure of [
      () =>
        api.GET.mockResolvedValueOnce(answer(503, undefined, { detail: "Away.", code: "ai_unavailable" })),
      () => api.GET.mockRejectedValueOnce(new TypeError("Failed to fetch")),
    ]) {
      failure();
      await act(async () => fireEvent.click(screen.getByRole("button", { name: "Refresh" })));
      expect(screen.getByText("the checkout page")).toBeTruthy();
    }
    expect(screen.queryByText("the sign-in form")).toBeNull();
  });

  it("still sends a real 401 to sign-in", async () => {
    api.GET.mockResolvedValueOnce(answer(401, undefined, { detail: "Sign in." }));
    open();
    expect(await screen.findByText("the sign-in form")).toBeTruthy();
    expect(session.clear).toHaveBeenCalled();
  });

  describe("asks again quietly until it answers", () => {
    afterEach(() => vi.useRealTimers());

    it("swaps to the member's view on its own once the API is back, without a reload", async () => {
      vi.useFakeTimers();
      api.GET.mockResolvedValueOnce(answer(503, undefined, { detail: "Something’s wrong on our side." }));
      openPublic();
      await act(async () => {});
      expect(screen.getByText("unsure")).toBeTruthy();
      // Still down at the first quiet check, then back at the next one.
      api.GET.mockResolvedValueOnce(answer(502, undefined, { detail: "Bad gateway." }));
      await act(async () => vi.advanceTimersByTimeAsync(5_000));
      expect(screen.getByText("unsure")).toBeTruthy();
      api.GET.mockResolvedValueOnce(answer(200, MEMBER));
      await act(async () => vi.advanceTimersByTimeAsync(10_000));
      expect(screen.getByText("member Ada")).toBeTruthy();
      // Once answered, it stops asking.
      const calls = api.GET.mock.calls.length;
      await act(async () => vi.advanceTimersByTimeAsync(120_000));
      expect(api.GET.mock.calls.length).toBe(calls);
      expect(session.clear).not.toHaveBeenCalled();
    });

    it("asks again as soon as the connection or the tab comes back", async () => {
      api.GET.mockRejectedValueOnce(new TypeError("Failed to fetch"));
      openPublic();
      expect(await screen.findByText("unsure")).toBeTruthy();
      api.GET.mockResolvedValueOnce(answer(503, undefined, { detail: "Away.", code: "ai_unavailable" }));
      await act(async () => window.dispatchEvent(new Event("online")));
      expect(screen.getByText("unsure")).toBeTruthy();
      api.GET.mockResolvedValueOnce(answer(200, MEMBER));
      await act(async () => document.dispatchEvent(new Event("visibilitychange")));
      expect(await screen.findByText("member Ada")).toBeTruthy();
    });

    it("lands on the visitor's view if the quiet check finds no session", async () => {
      api.GET.mockResolvedValueOnce(answer(503, undefined, { detail: "Something’s wrong on our side." }));
      openPublic();
      expect(await screen.findByText("unsure")).toBeTruthy();
      api.GET.mockResolvedValueOnce(answer(401, undefined, { detail: "Sign in." }));
      await act(async () => window.dispatchEvent(new Event("online")));
      expect(await screen.findByText("visitor")).toBeTruthy();
    });
  });
});
