import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, vi } from "vitest";
import { AuthProvider } from "../features/auth/AuthProvider";
import { fakeAuth, signedIn, signedOut, unsure } from "../test/fakeAuth";
import { AppShell, NAV_ITEMS } from "./AppShell";

vi.mock("../features/auth/AuthProvider", async (original) => ({
  ...(await original<typeof import("../features/auth/AuthProvider")>()),
  useAuth: () => fakeAuth.value,
}));

function Broken(): never {
  throw new Error("This page has a bug.");
}

function renderAt(path: string) {
  render(
    <AuthProvider>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route element={<AppShell />}>
            <Route path="/" element={<p>shelf page</p>} />
            <Route path="/my-book" element={<p>book page</p>} />
            <Route path="/checkouts" element={<h1>Checkouts</h1>} />
            <Route path="/past-meets" element={<Broken />} />
          </Route>
        </Routes>
      </MemoryRouter>
    </AuthProvider>,
  );
}

describe("AppShell", () => {
  beforeEach(() => signedIn());
  it("returns to the shelf from the Trove wordmark", () => {
    renderAt("/my-book");
    fireEvent.click(screen.getByRole("link", { name: "Trove home" }));
    expect(screen.getByText("shelf page")).toBeTruthy();
  });

  it("gives a visitor search and Join only, with no places or avatar", () => {
    signedOut();
    renderAt("/");
    expect(screen.getByRole("link", { name: "Join" }).getAttribute("href")).toBe("/sign-up");
    expect(screen.queryByRole("navigation", { name: "Main" })).toBeNull();
    expect(screen.queryByRole("link", { name: "Settings" })).toBeNull();
    expect(screen.queryByRole("link", { name: "Sign in" })).toBeNull();
    expect(screen.getByText("shelf page")).toBeTruthy();
  });

  it("offers neither Join nor a member's places while the account can't be checked", () => {
    // QC 2026-12-08: a member whose /auth/me failed was shown Join, which led them to sign-up.
    unsure();
    renderAt("/");
    expect(screen.queryByRole("link", { name: "Join" })).toBeNull();
    expect(screen.queryByRole("navigation", { name: "Main" })).toBeNull();
    expect(screen.queryByRole("link", { name: "My book" })).toBeNull();
    expect(screen.queryByRole("searchbox")).toBeNull();
    expect(screen.getByRole("link", { name: "Trove home" })).toBeTruthy();
    expect(screen.getByText("shelf page")).toBeTruthy();
  });

  it("links to every main page", () => {
    renderAt("/");
    const nav = screen.getByRole("navigation", { name: "Main" });
    for (const item of NAV_ITEMS) {
      const link = nav.querySelector(`a[href="${item.to}"]`);
      expect(link?.textContent).toBe(item.label);
    }
  });

  it("marks only the current page", () => {
    renderAt("/my-book");
    expect(screen.getByRole("link", { name: "My book" }).getAttribute("aria-current")).toBe("page");
    expect(screen.getByRole("link", { name: "Shelf" }).getAttribute("aria-current")).toBeNull();
    expect(screen.getByText("book page")).toBeTruthy();
  });

  it("reaches your book, and Settings under it, from the avatar, which is underlined there", () => {
    renderAt("/");
    expect(screen.queryByRole("link", { name: "My book" })?.getAttribute("href")).toBe("/my-book");
    // My book is no longer a place in the nav.
    expect(screen.getByRole("navigation", { name: "Main" }).textContent).not.toContain("My book");
    fireEvent.click(screen.getByRole("link", { name: "My book" }));
    expect(screen.getByRole("link", { name: "My book" }).getAttribute("aria-current")).toBe("page");
  });

  it("puts focus on the new page's heading after moving to another page", async () => {
    renderAt("/");
    const link = screen.getByRole("link", { name: "Checkouts" });
    link.focus();
    fireEvent.click(link);
    const heading = await screen.findByRole("heading", { name: "Checkouts" });
    await waitFor(() => expect(document.activeElement).toBe(heading));
  });

  it("doesn't move focus on the first page", async () => {
    renderAt("/checkouts");
    await new Promise((done) => setTimeout(done, 50));
    expect(document.activeElement).toBe(document.body);
  });

  it("keeps the top bar when a page breaks, and offers a way on", () => {
    const quiet = vi.spyOn(console, "error").mockImplementation(() => undefined);
    renderAt("/past-meets");
    // The sitewide "Something broke" page (ErrorPages), under the header.
    expect(screen.getByRole("heading", { name: "Something went wrong on my side." })).toBeTruthy();
    expect(screen.getByText("Something broke")).toBeTruthy();
    expect(screen.getByRole("navigation", { name: "Main" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Try again" })).toBeTruthy();
    expect(screen.getByRole("link", { name: "Browse the shelf" }).getAttribute("href")).toBe("/");
    quiet.mockRestore();
  });

  it("clears a broken page when the member moves on", () => {
    const quiet = vi.spyOn(console, "error").mockImplementation(() => undefined);
    renderAt("/past-meets");
    fireEvent.click(screen.getByRole("link", { name: "Shelf" }));
    expect(screen.queryByText("Something broke")).toBeNull();
    expect(screen.getByText("shelf page")).toBeTruthy();
    quiet.mockRestore();
  });

  it("folds the places into the phone's menu, which closes on a choice or Escape", async () => {
    renderAt("/");
    const button = screen.getByRole("button", { name: "Menu" });
    fireEvent.click(button);
    const menu = screen.getByRole("dialog", { name: "Menu" });
    const places = menu.querySelector("nav");
    expect([...(places?.querySelectorAll("a") ?? [])].map((link) => link.textContent)).toEqual(
      NAV_ITEMS.map((item) => item.label),
    );
    expect(menu.querySelector('a[href="/my-book#settings"]')).toBeTruthy();
    expect(menu.querySelector('a[href="/my-book"]')).toBeNull();
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("dialog", { name: "Menu" })).toBeNull();
    await waitFor(() => expect(document.activeElement).toBe(button));
    fireEvent.click(button);
    const settings = screen
      .getByRole("dialog", { name: "Menu" })
      .querySelector<HTMLElement>('a[href="/my-book#settings"]');
    if (settings) fireEvent.click(settings);
    expect(await screen.findByText("book page")).toBeTruthy();
    expect(screen.queryByRole("dialog", { name: "Menu" })).toBeNull();
  });

  it("closes the phone's menu when the window widens past the phone layout", () => {
    // A window that starts phone-narrow, then widens (a rotated tablet, a resized window).
    let narrow = true;
    const listeners = new Set<() => void>();
    const list = {
      get matches() {
        return narrow;
      },
      addEventListener: (_: string, listener: () => void) => listeners.add(listener),
      removeEventListener: (_: string, listener: () => void) => listeners.delete(listener),
    };
    vi.stubGlobal("matchMedia", () => list);
    try {
      renderAt("/");
      fireEvent.click(screen.getByRole("button", { name: "Menu" }));
      expect(screen.getByRole("dialog", { name: "Menu" })).toBeTruthy();
      narrow = false;
      act(() => {
        for (const listener of listeners) listener();
      });
      expect(screen.queryByRole("dialog", { name: "Menu" })).toBeNull();
    } finally {
      vi.unstubAllGlobals();
    }
  });

  it("goes to search with / without scrolling the page to the field", () => {
    renderAt("/");
    const field = screen.getByRole("searchbox", { name: "Search books and people" }) as HTMLInputElement;
    const focus = vi.spyOn(field, "focus").mockImplementation(() => undefined);
    fireEvent.keyDown(document.body, { key: "/" });
    expect(focus).toHaveBeenCalledWith({ preventScroll: true });
  });

  it("holds the page still and out of reach while a member searches, and the wordmark closes search", async () => {
    vi.stubGlobal(
      "ResizeObserver",
      class {
        observe() {}
        disconnect() {}
      },
    );
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response("{}", { status: 404 })),
    );
    try {
      renderAt("/");
      const room = screen.getByText("shelf page").closest(".shell-room") as HTMLElement;
      fireEvent.focus(screen.getByRole("searchbox", { name: "Search books and people" }));
      expect(screen.getByRole("searchbox", { name: "Ask anything" })).toBeTruthy();
      expect(room.hasAttribute("inert")).toBe(true);
      expect(document.documentElement.style.overflow).toBe("hidden");

      fireEvent.click(screen.getByRole("link", { name: "Trove home" }));
      await waitFor(() => expect(room.hasAttribute("inert")).toBe(false));
      expect(document.documentElement.style.overflow).toBe("");
      expect(screen.getByRole("searchbox", { name: "Search books and people" })).toBeTruthy();
    } finally {
      vi.unstubAllGlobals();
    }
  });
});
