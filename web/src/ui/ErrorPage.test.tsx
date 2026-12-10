import { act, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { api } from "../api/client";
import { isAway, pageErrorKind, requestRef } from "../api/errors";
import { STATUS_EVERY_MS } from "../api/status";
import { ErrorPage, OPEN_SEARCH } from "./ErrorPage";

function page(element: React.ReactElement) {
  return render(<MemoryRouter>{element}</MemoryRouter>);
}

function status(librarian: "ok" | "away") {
  return { data: { librarian }, error: undefined, response: new Response(null, { status: 200 }) } as never;
}

describe("ErrorPage", () => {
  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it("lost: not on the shelf, with the shelf and its search", () => {
    const opened = vi.fn();
    window.addEventListener(OPEN_SEARCH, opened);
    page(<ErrorPage kind="lost" />);
    expect(screen.getByRole("heading", { level: 1, name: "That page isn’t on the shelf." })).toBeTruthy();
    expect(screen.getByText("Not on the shelf")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Browse the shelf" }).getAttribute("href")).toBe("/");
    fireEvent.click(screen.getByRole("button", { name: "Search the shelf" }));
    expect(opened).toHaveBeenCalledTimes(1);
    window.removeEventListener(OPEN_SEARCH, opened);
    expect(document.title).toBe("Not on the shelf · Trove");
  });

  it("broke: the request's reference after the label, and Try again", () => {
    const retry = vi.fn();
    page(<ErrorPage kind="broke" refId="7Q2X" onRetry={retry} />);
    expect(screen.getByRole("heading", { level: 1, name: "Something went wrong on my side." })).toBeTruthy();
    expect(screen.getByText("Something broke").textContent).toBe("Something broke · Ref. 7Q2X");
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(retry).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("link", { name: "Browse the shelf" })).toBeTruthy();
  });

  it("broke without a request (a bug in the page) has no reference", () => {
    page(<ErrorPage kind="broke" />);
    expect(screen.getByText("Something broke").textContent).toBe("Something broke");
  });

  it("offline: one Try again, and back online it tries by itself once the ink returns", () => {
    vi.useFakeTimers();
    const retry = vi.fn();
    const { container } = page(<ErrorPage kind="offline" onRetry={retry} />);
    expect(
      screen.getByRole("heading", { level: 1, name: "I can’t reach the library right now." }),
    ).toBeTruthy();
    expect(screen.getAllByRole("button").map((button) => button.textContent)).toEqual(["Try again"]);
    act(() => {
      window.dispatchEvent(new Event("online"));
    });
    expect(container.querySelector(".err")?.hasAttribute("data-back")).toBe(true);
    expect(retry).not.toHaveBeenCalled();
    act(() => {
      vi.advanceTimersByTime(300);
    });
    expect(retry).toHaveBeenCalledTimes(1);
  });

  it("away: the shelf and your checkouts; when the Librarian is back they wake, then the page carries on", async () => {
    vi.useFakeTimers();
    const get = vi.spyOn(api, "GET").mockResolvedValueOnce(status("away")).mockResolvedValue(status("ok"));
    const back = vi.fn();
    const { container } = page(<ErrorPage kind="away" onBack={back} firstLookMs={60_000} />);
    expect(
      screen.getByRole("heading", { level: 1, name: "I’ve stepped away from my desk for a little while." }),
    ).toBeTruthy();
    expect(screen.getByText("The Librarian is away")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Browse the shelf" }).getAttribute("href")).toBe("/");
    expect(screen.getByRole("link", { name: "Your checkouts" }).getAttribute("href")).toBe("/checkouts");
    expect(container.querySelector(".err-lib")?.getAttribute("data-expression")).toBe("rest");

    // Nothing is asked before the 503's Retry-After.
    await act(() => vi.advanceTimersByTimeAsync(59_000));
    expect(get).not.toHaveBeenCalled();
    await act(() => vi.advanceTimersByTimeAsync(1_000));
    expect(get).toHaveBeenCalledWith("/status");
    expect(back).not.toHaveBeenCalled();

    await act(() => vi.advanceTimersByTimeAsync(STATUS_EVERY_MS));
    expect(container.querySelector(".err-lib")?.getAttribute("data-expression")).toBe("wake");
    expect(back).not.toHaveBeenCalled();
    // Wake plays once (2.3s) and holds 1.5s; then the words and floor fade, and only then does the page go on.
    await act(() => vi.advanceTimersByTimeAsync(3_800));
    expect(container.querySelector(".err")?.hasAttribute("data-leaving")).toBe(true);
    expect(back).not.toHaveBeenCalled();
    await act(() => vi.advanceTimersByTimeAsync(300));
    expect(back).toHaveBeenCalledTimes(1);
  });

  it("away: the next screen is read while the Librarian wakes, and the pair stays up until it's ready", async () => {
    vi.useFakeTimers();
    vi.spyOn(api, "GET").mockResolvedValue(status("ok"));
    let ready: (show: () => void) => void = () => {};
    const prepare = vi.fn(() => new Promise<() => void>((resolve) => (ready = resolve)));
    const shown = vi.fn();
    const { container } = page(<ErrorPage kind="away" prepareBack={prepare} firstLookMs={1_000} />);
    await act(() => vi.advanceTimersByTimeAsync(1_000));
    // The read starts with Wake, not after the hold.
    expect(prepare).toHaveBeenCalledTimes(1);
    expect(container.querySelector(".err-lib")?.getAttribute("data-expression")).toBe("wake");
    // The hold is over but the read isn't: nothing fades, the woken pair stays.
    await act(() => vi.advanceTimersByTimeAsync(10_000));
    expect(container.querySelector(".err")?.hasAttribute("data-leaving")).toBe(false);
    await act(async () => ready(shown));
    expect(container.querySelector(".err")?.hasAttribute("data-leaving")).toBe(true);
    expect(shown).not.toHaveBeenCalled();
    await act(() => vi.advanceTimersByTimeAsync(300));
    expect(shown).toHaveBeenCalledTimes(1);
  });

  it("gives the tab its page's name back once the error has gone", () => {
    document.title = "Keeping a Small Press Alive · Trove";
    const { unmount } = page(<ErrorPage kind="broke" />);
    expect(document.title).toBe("Something broke · Trove");
    unmount();
    expect(document.title).toBe("Keeping a Small Press Alive · Trove");
  });

  it("away, with reduced motion: no Wake, the page simply comes back", async () => {
    vi.stubGlobal("matchMedia", (query: string) => ({
      matches: query === "(prefers-reduced-motion: reduce)",
    }));
    vi.useFakeTimers();
    vi.spyOn(api, "GET").mockResolvedValue(status("ok"));
    const back = vi.fn();
    page(<ErrorPage kind="away" onBack={back} firstLookMs={1_000} />);
    await act(() => vi.advanceTimersByTimeAsync(1_000));
    expect(back).toHaveBeenCalledTimes(1);
    vi.unstubAllGlobals();
  });
});

describe("page errors", () => {
  const away = { detail: "x", code: "ai_unavailable" };
  const response = (code: number, headers: Record<string, string> = {}) =>
    new Response(null, { status: code, headers });

  it("reads which page a failed load shows", () => {
    expect(pageErrorKind({ detail: "Not found" }, response(404))).toBe("lost");
    // Not yours looks the same as gone.
    expect(pageErrorKind({ detail: "Forbidden" }, response(403))).toBe("lost");
    expect(pageErrorKind(away, response(503))).toBe("away");
    expect(pageErrorKind({ detail: "Database down" }, response(503))).toBe("broke");
    expect(pageErrorKind({ detail: "x" }, response(500))).toBe("broke");
    expect(pageErrorKind(undefined, undefined)).toBe("offline");
  });

  it("knows the Librarian away only by its code", () => {
    expect(isAway(away)).toBe(true);
    expect(isAway({ detail: "The Librarian has stepped away" })).toBe(false);
    expect(isAway(null)).toBe(false);
  });

  it("keeps the request id's last four characters", () => {
    expect(requestRef(response(500, { "X-Request-Id": "ABCDEF7Q2X" }))).toBe("7Q2X");
    expect(requestRef(response(500))).toBeNull();
    expect(requestRef(undefined)).toBeNull();
  });
});
