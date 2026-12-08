import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { fakeAuth, signedIn, signedOut, unsure } from "../../test/fakeAuth";
import { AskButton } from "./AskButton";

vi.mock("../auth/AuthProvider", async (original) => ({
  ...(await original<typeof import("../auth/AuthProvider")>()),
  useAuth: () => fakeAuth.value,
}));

afterEach(cleanup);

function renderButton(canCheckOut: boolean, onJoin?: () => void) {
  render(
    <MemoryRouter>
      <AskButton bookId="b1" canCheckOut={canCheckOut} onJoin={onJoin} />
    </MemoryRouter>,
  );
}

describe("Ask to check out on a book that can't be checked out (unclaimed or a sample)", () => {
  it.each([
    ["a member", signedIn, undefined],
    ["a visitor on desktop", signedOut, undefined],
    ["a visitor on a phone", signedOut, () => {}],
  ])("is shown disabled to %s, with nothing to follow", (_who, signIn, onJoin) => {
    signIn();
    renderButton(false, onJoin);
    const button = screen.getByRole("button", { name: "Ask to check out" }) as HTMLButtonElement;
    expect(button.disabled).toBe(true);
    expect(screen.queryByRole("link")).toBeNull();
  });

  it("stays a link on any other book", () => {
    signedIn();
    renderButton(true);
    expect(screen.getByRole("link", { name: "Ask to check out" }).getAttribute("href")).toBe(
      "/checkouts/new/b1",
    );
  });
});

describe("Ask to check out while the account can't be checked", () => {
  it("goes to the request, which retries by itself, never to Join", () => {
    unsure();
    const onJoin = vi.fn();
    renderButton(true, onJoin);
    expect(screen.getByRole("link", { name: "Ask to check out" }).getAttribute("href")).toBe(
      "/checkouts/new/b1",
    );
  });
});
