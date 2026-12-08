import { act, render, screen } from "@testing-library/react";
import { useState } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { LoadingGate, PageLoading } from "./Loading";

function Page({ ready }: { ready: boolean }) {
  return (
    <main>
      <h1>Checkouts</h1>
      {!ready && <PageLoading />}
    </main>
  );
}

let finish: () => void = () => undefined;
function Harness() {
  const [ready, setReady] = useState(false);
  finish = () => setReady(true);
  return (
    <LoadingGate>
      <Page ready={ready} />
    </LoadingGate>
  );
}

const root = () => document.querySelector(".loading-root") as HTMLElement;

beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());

describe("LoadingGate", () => {
  it("keeps the page hidden while it loads, and shows it all at once", async () => {
    render(<Harness />);
    expect(root().dataset.hidden).toBe("true");
    await act(async () => finish());
    expect(root().dataset.hidden).toBeUndefined();
  });

  it("shows no placeholder for a fast page", async () => {
    render(<Harness />);
    await act(async () => vi.advanceTimersByTime(150));
    expect(screen.queryByRole("status")).toBeNull();
    await act(async () => finish());
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("shows the Librarian fetching once a page is slow, and lets it go when the page is ready", async () => {
    render(<Harness />);
    await act(async () => vi.advanceTimersByTime(250));
    expect(screen.getByRole("status", { name: "Loading" })).toBeTruthy();
    expect(document.querySelector("[data-expression]")?.getAttribute("data-expression")).toBe("fetch");
    await act(async () => vi.advanceTimersByTime(600));
    await act(async () => finish());
    expect(root().dataset.hidden).toBeUndefined();
    await act(async () => vi.advanceTimersByTime(200));
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("keeps the Librarian up at least 600ms, so it never flashes", async () => {
    render(<Harness />);
    await act(async () => vi.advanceTimersByTime(250));
    await act(async () => finish());
    await act(async () => vi.advanceTimersByTime(100));
    expect(root().dataset.hidden).toBe("true");
    expect(screen.getByRole("status", { name: "Loading" })).toBeTruthy();
    await act(async () => vi.advanceTimersByTime(600));
    expect(root().dataset.hidden).toBeUndefined();
  });

  it("turns curious once at 6s into the wait", async () => {
    render(<Harness />);
    await act(async () => vi.advanceTimersByTime(250));
    await act(async () => vi.advanceTimersByTime(5_500));
    expect(document.querySelector("[data-expression]")?.getAttribute("data-expression")).toBe("fetch");
    await act(async () => vi.advanceTimersByTime(300));
    const glasses = document.querySelector("[data-expression]");
    expect(glasses?.getAttribute("data-expression")).toBe("curious");
  });

  it("never hides the page for good", async () => {
    render(<Harness />);
    await act(async () => vi.advanceTimersByTime(10_001));
    expect(root().dataset.hidden).toBeUndefined();
  });

  it("shows a page with nothing to load straight away", async () => {
    render(
      <LoadingGate>
        <p>Sign in</p>
      </LoadingGate>,
    );
    await act(async () => undefined);
    expect(root().dataset.hidden).toBeUndefined();
  });
});
