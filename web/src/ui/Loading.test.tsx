import { act, fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { Link, MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { HeldOutlet, LoadingGate, PageLoading } from "./Loading";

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

  it("shows no placeholder for a wait under a second", async () => {
    render(<Harness />);
    await act(async () => vi.advanceTimersByTime(950));
    expect(screen.queryByRole("status")).toBeNull();
    await act(async () => finish());
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("shows the Librarian fetching once a page is slow, and lets it go when the page is ready", async () => {
    render(<Harness />);
    await act(async () => vi.advanceTimersByTime(1_050));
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
    await act(async () => vi.advanceTimersByTime(1_050));
    await act(async () => finish());
    await act(async () => vi.advanceTimersByTime(100));
    expect(root().dataset.hidden).toBe("true");
    expect(screen.getByRole("status", { name: "Loading" })).toBeTruthy();
    await act(async () => vi.advanceTimersByTime(600));
    expect(root().dataset.hidden).toBeUndefined();
  });

  it("turns curious once at 6s into the wait", async () => {
    render(<Harness />);
    await act(async () => vi.advanceTimersByTime(1_050));
    await act(async () => vi.advanceTimersByTime(4_700));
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

let finishNext: () => void = () => undefined;
function Next() {
  const [ready, setReady] = useState(false);
  finishNext = () => setReady(true);
  return (
    <main>
      <h1>Checkouts</h1>
      {!ready && <PageLoading />}
    </main>
  );
}

function Frame() {
  return (
    <>
      <Link to="/checkouts">Checkouts</Link>
      <HeldOutlet />
    </>
  );
}

function App() {
  return (
    <MemoryRouter initialEntries={["/"]}>
      <LoadingGate>
        <Routes>
          <Route element={<Frame />}>
            <Route path="/" element={<h1>Shelf</h1>} />
            <Route path="/checkouts" element={<Next />} />
          </Route>
        </Routes>
      </LoadingGate>
    </MemoryRouter>
  );
}

const page = (name: string) =>
  screen.getByRole("heading", { name, hidden: true }).closest(".held-page") as HTMLElement;

describe("HeldOutlet", () => {
  it("keeps the page on screen while the next one loads, then swaps it in whole", async () => {
    render(<App />);
    await act(async () => undefined);
    await act(async () => fireEvent.click(screen.getByRole("link", { name: "Checkouts" })));
    expect(page("Shelf").dataset.incoming).toBeUndefined();
    expect(page("Checkouts").dataset.incoming).toBe("true");
    expect(root().dataset.hidden).toBeUndefined();
    await act(async () => vi.advanceTimersByTime(500));
    await act(async () => finishNext());
    // The page going fades out over the new one where it stood, then is gone.
    expect(page("Shelf").dataset.leaving).toBe("true");
    expect(page("Shelf").getAttribute("aria-hidden")).toBe("true");
    expect(page("Checkouts").dataset.incoming).toBeUndefined();
    expect(screen.queryByRole("status")).toBeNull();
    await act(async () => vi.advanceTimersByTime(220));
    expect(screen.queryByRole("heading", { name: "Shelf", hidden: true })).toBeNull();
  });

  it("cuts without the fade when motion is reduced", async () => {
    vi.stubGlobal("matchMedia", (query: string) => ({ matches: query.includes("reduce"), media: query }));
    render(<App />);
    await act(async () => undefined);
    await act(async () => fireEvent.click(screen.getByRole("link", { name: "Checkouts" })));
    await act(async () => finishNext());
    expect(screen.queryByRole("heading", { name: "Shelf", hidden: true })).toBeNull();
    vi.unstubAllGlobals();
  });

  it("hands a wait past a second to the Librarian, at once", async () => {
    render(<App />);
    await act(async () => undefined);
    await act(async () => fireEvent.click(screen.getByRole("link", { name: "Checkouts" })));
    await act(async () => vi.advanceTimersByTime(1_000));
    await act(async () => vi.advanceTimersByTime(0));
    expect(screen.queryByRole("heading", { name: "Shelf", hidden: true })).toBeNull();
    expect(root().dataset.hidden).toBe("true");
    expect(screen.getByRole("status", { name: "Loading" })).toBeTruthy();
    await act(async () => vi.advanceTimersByTime(600));
    await act(async () => finishNext());
    expect(root().dataset.hidden).toBeUndefined();
  });
});
