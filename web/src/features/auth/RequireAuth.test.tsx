import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { SignedOutOnly } from "./RequireAuth";

const auth = vi.hoisted(() => ({ user: null as unknown, loading: false, sessionEnded: false }));
vi.mock("./AuthProvider", () => ({ useAuth: () => auth }));

function open(path: string, state?: unknown) {
  return render(
    <MemoryRouter initialEntries={[{ pathname: path, state }]}>
      <Routes>
        <Route element={<SignedOutOnly />}>
          <Route path="/sign-up" element={<p>the join form</p>} />
          <Route path="/sign-in" element={<p>the sign-in form</p>} />
        </Route>
        <Route path="/" element={<p>the shelf</p>} />
        <Route path="/checkouts" element={<p>your checkouts</p>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("SignedOutOnly", () => {
  beforeEach(() => {
    auth.user = null;
    auth.loading = false;
  });

  it("shows the form to a visitor", () => {
    open("/sign-up");
    expect(screen.getByText("the join form")).toBeTruthy();
  });

  it("sends a signed-in member home instead of a second account's form", () => {
    auth.user = { id: "u1" };
    open("/sign-up");
    expect(screen.getByText("the shelf")).toBeTruthy();
  });

  it("or back to the page that sent them", () => {
    auth.user = { id: "u1" };
    open("/sign-in", { from: { pathname: "/checkouts", search: "", hash: "" } });
    expect(screen.getByText("your checkouts")).toBeTruthy();
  });

  it("leaves a member who signs in on the page to where the page sends them", () => {
    const { rerender } = open("/sign-in");
    auth.user = { id: "u1" };
    rerender(
      <MemoryRouter initialEntries={["/sign-in"]}>
        <Routes>
          <Route element={<SignedOutOnly />}>
            <Route path="/sign-in" element={<p>the sign-in form</p>} />
          </Route>
          <Route path="/" element={<p>the shelf</p>} />
        </Routes>
      </MemoryRouter>,
    );
    expect(screen.getByText("the sign-in form")).toBeTruthy();
  });
});
