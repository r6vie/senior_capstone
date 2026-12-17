import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AuthPage } from "./AuthPage";
import { NeedsVerification } from "./AuthProvider";
import { joinReturn, setJoinReturn } from "./joinReturn";

const api = vi.hoisted(() => ({ POST: vi.fn(), GET: vi.fn() }));
const auth = vi.hoisted(() => ({ signIn: vi.fn(), signUp: vi.fn() }));

vi.mock("../../api/client", () => ({ api }));
vi.mock("./AuthProvider", async (importOriginal) => ({
  ...(await importOriginal<typeof import("./AuthProvider")>()),
  useAuth: () => auth,
}));

function Where() {
  const location = useLocation();
  return (
    <p>
      at {location.pathname}
      {location.search}
      {location.state?.openSearch ? ` searching ${location.state.query}` : ""}
    </p>
  );
}

function renderPage(
  mode: "sign-in" | "sign-up",
  url: string | { pathname: string; state: unknown } = `/${mode}`,
) {
  render(
    <MemoryRouter initialEntries={[url]}>
      <Routes>
        <Route path="*" element={<AuthPage mode={mode} />} />
        <Route path="/" element={<Where />} />
        <Route path="/sign-in" element={<AuthPage mode="sign-in" />} />
        <Route path="/sign-up" element={<AuthPage mode="sign-up" />} />
        <Route path="/verify" element={<Where />} />
        <Route path="/done" element={<Where />} />
        <Route path="/interview" element={<Where />} />
        <Route path="/checkouts/new/:bookId" element={<Where />} />
      </Routes>
    </MemoryRouter>,
  );
}

const radio = (name: string) => screen.getByRole("radio", { name }) as HTMLInputElement;
const press = (name: string) => fireEvent.click(screen.getByRole("button", { name }));
const field = (label: string | RegExp) => screen.getByLabelText(label) as HTMLInputElement;
const card = () => screen.queryByRole("heading", { name: "Who are you?" });

/** Past "Who are you?" (WhoStep.test.tsx covers the card itself), to the account form. */
function pastCard(studied = "I was there before", role = "A student") {
  fireEvent.click(radio(role));
  fireEvent.click(radio(studied));
  press("Continue");
}

function fillIn(email: string) {
  fireEvent.change(field("First name"), { target: { value: "Sam" } });
  fireEvent.change(field("Last name"), { target: { value: "Lee" } });
  fireEvent.change(field(/^Email/), { target: { value: email } });
  fireEvent.change(field(/^Password/), { target: { value: "a long test passphrase" } });
  press("Create account");
}

const aBook = () => api.GET.mockResolvedValue({ data: { id: "b1", title: "A Book", design: null } });

beforeEach(() => {
  vi.resetAllMocks();
  localStorage.clear();
  sessionStorage.clear();
});

function linkHref(name: string) {
  return screen.getByRole("link", { name }).getAttribute("href");
}

describe("AuthPage", () => {
  it("never sends a plain sign-in to an abandoned join's book, and forgets it", async () => {
    setJoinReturn({ kind: "checkout", bookId: "b1" });
    auth.signIn.mockResolvedValue(undefined);
    renderPage("sign-in", "/sign-in");
    fireEvent.change(screen.getByLabelText(/^Email/), { target: { value: "sam@case.edu" } });
    fireEvent.change(screen.getByLabelText(/^Password/), { target: { value: "a long test passphrase" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    await waitFor(() => expect(auth.signIn).toHaveBeenCalled());
    expect(screen.queryByText(/at \/checkouts/)).toBeNull();
    expect(joinReturn()).toBeNull();
  });

  it("keeps the button red while signing in, and dims the way across so it can't be followed", async () => {
    auth.signIn.mockReturnValue(new Promise(() => {}));
    renderPage("sign-in", "/sign-in");
    fireEvent.change(screen.getByLabelText(/^Email/), { target: { value: "sam@case.edu" } });
    fireEvent.change(screen.getByLabelText(/^Password/), { target: { value: "a long test passphrase" } });
    const button = screen.getByRole("button", { name: "Sign in" });
    fireEvent.click(button);
    await waitFor(() => expect(button.getAttribute("aria-busy")).toBe("true"));
    // aria-disabled would draw the button grey; it stays the red button with its dots.
    expect(button.hasAttribute("aria-disabled")).toBe(false);
    const across = screen.getByRole("link", { name: "Create an account" });
    expect(across.hasAttribute("data-off")).toBe(true);
    expect(across.getAttribute("tabindex")).toBe("-1");
    fireEvent.click(across);
    expect(screen.queryByText(/at \/sign-up/)).toBeNull();
  });

  it("forgets a kept return after half an hour", () => {
    vi.useFakeTimers();
    setJoinReturn({ kind: "search", query: "night shifts" });
    expect(joinReturn()).toEqual({ kind: "search", query: "night shifts" });
    vi.advanceTimersByTime(31 * 60 * 1000);
    expect(joinReturn()).toBeNull();
    vi.useRealTimers();
  });

  it("asks for a first and last name when signing up", () => {
    renderPage("sign-up");
    pastCard();
    expect(screen.getByLabelText("First name")).toBeTruthy();
    expect(screen.getByLabelText("Last name")).toBeTruthy();
  });

  it("letters the name onto the book's cover as it's typed", () => {
    renderPage("sign-up");
    pastCard();
    fireEvent.change(screen.getByLabelText("First name"), { target: { value: "Ingrid" } });
    fireEvent.change(screen.getByLabelText("Last name"), { target: { value: "Solberg" } });
    expect(document.querySelector(".auth-author")?.textContent).toBe("Ingrid Solberg");
  });

  it("letters the book's working title on the cover, with no caption box over the book", () => {
    renderPage("sign-in");
    expect(document.querySelector(".auth-booktitle")?.textContent).toBe("What Only You Know");
    expect(document.querySelector(".auth-cap")).toBeNull();
    expect(screen.queryByText("Your book is where you left it.")).toBeNull();
  });

  it("shows the password on request", () => {
    renderPage("sign-in");
    const field = screen.getByLabelText(/^Password/) as HTMLInputElement;
    expect(field.type).toBe("password");
    const show = screen.getByRole("button", { name: "Show password" });
    fireEvent.click(show);
    expect(field.type).toBe("text");
    expect(show.getAttribute("aria-pressed")).toBe("true");
    fireEvent.click(show);
    expect(field.type).toBe("password");
  });

  it("offers a way back in for a forgotten password", () => {
    renderPage("sign-in");
    expect(linkHref("Forgot your password?")).toBe("/reset-password");
  });

  it("doesn't ask for a name when signing in", () => {
    renderPage("sign-in");
    expect(screen.queryByLabelText("First name")).toBeNull();
    expect(screen.queryByLabelText("Last name")).toBeNull();
  });

  it("takes any email address, with no case.edu or invite instructions", () => {
    renderPage("sign-up");
    expect(screen.queryByText(/case\.edu/)).toBeNull();
    expect(screen.queryByText(/invite link/)).toBeNull();
    pastCard();
    expect(screen.queryByText(/case\.edu/)).toBeNull();
    expect(screen.queryByText(/invite link/)).toBeNull();
  });

  it("sends a student to the code page after signing up", async () => {
    auth.signUp.mockResolvedValue("verify");
    renderPage("sign-up");
    pastCard();
    fillIn("sam@case.edu");
    expect(await screen.findByText("at /verify?email=sam%40case.edu")).toBeTruthy();
    expect(auth.signUp).toHaveBeenCalledWith("Sam", "Lee", "sam@case.edu", "a long test passphrase", {
      role: "student",
      affiliations: ["alumni"],
    });
  });

  describe("joining through the card", () => {
    it("shows only the card first, in place of the At CWRU ticks, and never on sign-in", () => {
      renderPage("sign-up");
      expect(card()).toBeTruthy();
      expect(screen.queryByRole("checkbox")).toBeNull();
      expect(screen.queryByText("At CWRU")).toBeNull();
      expect(screen.queryByLabelText("First name")).toBeNull();
      expect(screen.queryByLabelText(/^Email/)).toBeNull();
      expect(screen.queryByLabelText(/^Password/)).toBeNull();
      expect(screen.queryByRole("button", { name: "Create account" })).toBeNull();
      cleanup();
      renderPage("sign-in");
      expect(card()).toBeNull();
      expect(screen.queryByRole("radio")).toBeNull();
    });

    it("moves focus to each step's heading, and goes back with nothing lost", () => {
      renderPage("sign-up");
      pastCard("I’m there now", "A professional");
      expect(card()).toBeNull();
      expect(document.activeElement?.textContent).toBe("Join Trove.");
      expect(screen.getByText(/By joining you agree/)).toBeTruthy();
      fireEvent.change(field("First name"), { target: { value: "Sam" } });
      press("Change who you are");
      expect(document.activeElement).toBe(card());
      expect(radio("A professional").checked).toBe(true);
      expect(radio("I’m there now").checked).toBe(true);
      press("Continue");
      expect(field("First name").value).toBe("Sam");
    });

    it("blocks No with nothing sent or kept, forgets the join, and still offers Sign in", async () => {
      setJoinReturn({ kind: "checkout", bookId: "b1" });
      aBook();
      renderPage("sign-up");
      fireEvent.click(await screen.findByRole("radio", { name: "A student" }));
      fireEvent.click(radio("I’m there now"));
      fireEvent.change(field(/^Where you live now/), { target: { value: "Cleveland" } });
      fireEvent.click(radio("No"));
      expect(screen.getByText("Trove isn’t open to you yet.")).toBeTruthy();
      expect(screen.queryByRole("button", { name: "Continue" })).toBeNull();
      expect(screen.queryByLabelText("First name")).toBeNull();
      expect(screen.getAllByRole("link", { name: /Sign in/ }).length).toBeGreaterThan(0);
      expect(sessionStorage.getItem("trove_join_draft") ?? "").not.toMatch(/Cleveland|not_cwru/);
      const look = screen.getByRole("link", { name: "Look around the shelf" });
      expect(look.getAttribute("href")).toBe("/");
      fireEvent.click(look);
      expect(joinReturn()).toBeNull();
      expect(auth.signUp).not.toHaveBeenCalled();
      expect(api.POST).not.toHaveBeenCalled();
    });

    it("keeps a half-filled card for reading the Terms, or a reload", () => {
      renderPage("sign-up");
      fireEvent.click(radio("A professional"));
      fireEvent.click(radio("I was there before"));
      fireEvent.change(field(/^Class year/), { target: { value: "2001" } });
      fireEvent.change(field(/^Where you live now/), { target: { value: "Akron" } });
      cleanup();
      renderPage("sign-up");
      expect(radio("A professional").checked).toBe(true);
      expect(radio("I was there before").checked).toBe(true);
      expect(field(/^Class year/).value).toBe("2001");
      expect(field(/^Where you live now/).value).toBe("Akron");
    });

    it("comes back to the account form with names and answers after Continue, never the password", async () => {
      auth.signUp.mockResolvedValue("verify");
      renderPage("sign-up");
      pastCard();
      fireEvent.change(field("First name"), { target: { value: "Sam" } });
      fireEvent.change(field(/^Email/), { target: { value: "sam@case.edu" } });
      fireEvent.change(field(/^Password/), { target: { value: "a long test passphrase" } });
      cleanup();
      renderPage("sign-up");
      expect(card()).toBeNull();
      expect(field("First name").value).toBe("Sam");
      expect(field(/^Email/).value).toBe("sam@case.edu");
      expect(field(/^Password/).value).toBe("");
      expect(sessionStorage.getItem("trove_join_draft")).not.toMatch(/passphrase/);
      fireEvent.change(field("Last name"), { target: { value: "Lee" } });
      fireEvent.change(field(/^Password/), { target: { value: "a long test passphrase" } });
      press("Create account");
      await waitFor(() => expect(auth.signUp).toHaveBeenCalled());
      expect(auth.signUp.mock.calls[0]?.[4]).toEqual({ role: "student", affiliations: ["alumni"] });
    });

    it("stands the requested book on the card", async () => {
      localStorage.setItem(
        "trove_join_return",
        JSON.stringify({ kind: "checkout", bookId: "b1", until: Date.now() + 60_000 }),
      );
      api.GET.mockResolvedValue({
        data: { id: "b1", title: "Night Shifts", author_name: "Rowan Bell", design: null },
      });
      renderPage("sign-up");
      await screen.findByRole("heading", { name: "Who are you?" });
      expect(screen.getByRole("img", { name: "Night Shifts, by Rowan Bell" })).toBeTruthy();
    });

    it("carries a requested book through the card to its request", async () => {
      setJoinReturn({ kind: "checkout", bookId: "b1" });
      aBook();
      auth.signUp.mockResolvedValue("signed-in");
      renderPage("sign-up");
      await screen.findByRole("radio", { name: "A student" });
      pastCard();
      expect(screen.getByRole("heading", { name: "Join Trove to ask." })).toBeTruthy();
      expect(linkHref("I have an account · Sign in")).toBe("/sign-in");
      fillIn("sam@case.edu");
      expect(await screen.findByText("at /checkouts/new/b1")).toBeTruthy();
    });

    it("carries a kept search through the card, back into search", async () => {
      setJoinReturn({ kind: "search", query: "night shifts" });
      auth.signUp.mockResolvedValue("signed-in");
      renderPage("sign-up");
      pastCard();
      fillIn("sam@case.edu");
      expect(await screen.findByText("at / searching night shifts")).toBeTruthy();
    });

    it.each([
      ["a requested book", { kind: "checkout", bookId: "b1" } as const, "at /checkouts/new/b1"],
      ["a kept search", { kind: "search", query: "nursing" } as const, "at / searching nursing"],
    ])("keeps %s for someone who signs in from the card instead", async (_what, kept, landed) => {
      setJoinReturn(kept);
      aBook();
      auth.signIn.mockResolvedValue(undefined);
      renderPage("sign-up");
      fireEvent.click(await screen.findByRole("link", { name: "I have an account · Sign in" }));
      await screen.findByRole("button", { name: "Sign in" });
      fireEvent.change(field(/^Email/), { target: { value: "sam@case.edu" } });
      fireEvent.change(field(/^Password/), { target: { value: "a long test passphrase" } });
      press("Sign in");
      expect(await screen.findByText(landed)).toBeTruthy();
    });
  });

  it("goes back to the page the member was on after the session ended", async () => {
    auth.signIn.mockResolvedValue(undefined);
    renderPage("sign-in", {
      pathname: "/sign-in",
      state: { from: { pathname: "/interview", search: "", hash: "" }, sessionEnded: true },
    });
    expect(screen.queryByText("Your book is where you left it.")).toBeNull();
    fireEvent.change(screen.getByLabelText(/^Email/), { target: { value: "sam@case.edu" } });
    fireEvent.change(screen.getByLabelText(/^Password/), { target: { value: "a long test passphrase" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByText("at /interview")).toBeTruthy();
  });

  it("sends someone who signs in before confirming to the code page", async () => {
    auth.signIn.mockRejectedValue(new NeedsVerification());
    renderPage("sign-in");
    fireEvent.change(screen.getByLabelText(/^Email/), { target: { value: "sam@case.edu" } });
    fireEvent.change(screen.getByLabelText(/^Password/), { target: { value: "a long test passphrase" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByText("at /verify?email=sam%40case.edu")).toBeTruthy();
  });

  it("shows the reason when sign-up is refused", async () => {
    auth.signUp.mockRejectedValue(new Error("An account with this email already exists."));
    renderPage("sign-up");
    pastCard();
    fillIn("ada@gmail.com");
    expect((await screen.findByRole("alert")).textContent).toContain(
      "An account with this email already exists.",
    );
  });
});
