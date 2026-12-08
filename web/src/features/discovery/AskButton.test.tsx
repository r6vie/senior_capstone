import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { fakeAuth, signedIn, signedOut } from "../../test/fakeAuth";
import { AskButton } from "./AskButton";

vi.mock("../auth/AuthProvider", async (original) => ({
  ...(await original<typeof import("../auth/AuthProvider")>()),
  useAuth: () => fakeAuth.value,
}));

afterEach(cleanup);

function renderButton(unclaimed: boolean, onJoin?: () => void) {
  render(
    <MemoryRouter>
      <AskButton bookId="b1" unclaimed={unclaimed} onJoin={onJoin} />
    </MemoryRouter>,
  );
}

describe("Ask to check out on a book whose author hasn't joined", () => {
  it.each([
    ["a member", signedIn, undefined],
    ["a visitor on desktop", signedOut, undefined],
    ["a visitor on a phone", signedOut, () => {}],
  ])("is shown disabled to %s, with nothing to follow", (_who, signIn, onJoin) => {
    signIn();
    renderButton(true, onJoin);
    const button = screen.getByRole("button", { name: "Ask to check out" }) as HTMLButtonElement;
    expect(button.disabled).toBe(true);
    expect(screen.queryByRole("link")).toBeNull();
  });

  it("stays a link on any other book", () => {
    signedIn();
    renderButton(false);
    expect(screen.getByRole("link", { name: "Ask to check out" }).getAttribute("href")).toBe(
      "/checkouts/new/b1",
    );
  });
});
