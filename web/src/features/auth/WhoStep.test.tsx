// The "Who are you?" step before an account exists (software-factory issue 16).
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { createFakeInterviewClient, resetFakeInterview } from "../interview/fakeInterviewClient";
import { InterviewPage } from "../interview/InterviewPage";
import { AuthPage } from "./AuthPage";
import { JoinSheet } from "./JoinSheet";
import type { RequestedBook } from "./RequestedBook";

const auth = vi.hoisted(() => ({ signUp: vi.fn(), user: null as unknown, refreshUser: vi.fn() }));
vi.mock("./AuthProvider", async (importOriginal) => ({
  ...(await importOriginal<typeof import("./AuthProvider")>()),
  useAuth: () => auth,
}));

beforeEach(() => {
  // The class years count from today; these expectations are written from 2026.
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date("2026-12-16T12:00:00"));
  vi.resetAllMocks();
  auth.user = null;
  auth.signUp.mockResolvedValue("verify");
  localStorage.clear();
  sessionStorage.clear();
  resetFakeInterview();
});

const show = (page = <AuthPage mode="sign-up" />) => render(<MemoryRouter>{page}</MemoryRouter>);
const radio = (name: string) => screen.getByRole("radio", { name }) as HTMLInputElement;
const press = (name: string) => fireEvent.click(screen.getByRole("button", { name }));
const type = (label: string | RegExp, value: string) =>
  fireEvent.change(screen.getByLabelText(label), { target: { value } });
const program = () => screen.getByRole("combobox", { name: /^Program/ }) as HTMLInputElement;
const year = () => screen.getByRole("combobox", { name: /^Class year/ }) as HTMLSelectElement;
const years = () => [...year().options].map((o) => Number(o.value)).filter(Boolean);
const range = (from: number, to: number) => Array.from({ length: to - from + 1 }, (_, i) => from + i);

function pickProgram(typed: string, option: string) {
  fireEvent.focus(program());
  fireEvent.change(program(), { target: { value: typed } });
  const item = screen.getByRole("option", { name: option });
  fireEvent.mouseDown(item);
  fireEvent.click(item);
}

async function createAccount() {
  press("Continue");
  type("First name", "Sam");
  type("Last name", "Lee");
  type(/^Email/, "sam@case.edu");
  type(/^Password/, "a long test passphrase");
  press("Create account");
  await waitFor(() => expect(auth.signUp).toHaveBeenCalled());
  return auth.signUp.mock.calls[0];
}

describe("Who are you?", () => {
  it("comes before name, email and password, and sends the answers with them", async () => {
    show();
    expect(screen.getByRole("heading", { name: "Who are you?" })).toBeTruthy();
    expect(screen.queryByLabelText("First name")).toBeNull();
    expect(screen.queryByLabelText(/^Password/)).toBeNull();
    expect(screen.queryByRole("combobox")).toBeNull();
    fireEvent.click(radio("A student"));
    fireEvent.click(radio("I’m there now"));
    pickProgram("computer sci", "Computer Science, BS");
    expect(years()).toEqual(range(2026, 2033));
    type(/^Class year/, "2028");
    type(/^Where you live now/, "Cleveland");
    expect(await createAccount()).toEqual([
      "Sam",
      "Lee",
      "sam@case.edu",
      "a long test passphrase",
      {
        role: "student",
        affiliation: "current_student",
        program: "Computer Science, BS",
        class_year: 2028,
        city: "Cleveland",
      },
    ]);
  });

  it("takes a program that isn't listed, and clears a year the new answer can't have", async () => {
    show();
    fireEvent.click(radio("A professional"));
    fireEvent.click(radio("I’m there now"));
    type(/^Class year/, "2028");
    pickProgram("zzzz", "Not listed");
    type("Your program", "Basket Weaving");
    fireEvent.click(radio("I was there before"));
    expect(year().value).toBe("");
    expect([...years()].sort((a, b) => a - b)).toEqual(range(1940, 2026));
    expect(years()[0]).toBe(2026);
    expect((await createAccount())?.[4]).toStrictEqual({
      role: "professional",
      affiliation: "alumni",
      program: "Basket Weaving",
    });
  });

  it("replaces a picked program when typed over, and shows half-typed words before keeping them", async () => {
    show();
    fireEvent.click(radio("A student"));
    fireEvent.click(radio("I’m there now"));
    pickProgram("computer sci", "Computer Science, BS");
    fireEvent.blur(program());
    fireEvent.focus(program());
    expect([program().selectionStart, program().selectionEnd]).toEqual([0, "Computer Science, BS".length]);
    fireEvent.change(program(), { target: { value: "nurs" } });
    fireEvent.blur(program());
    press("Continue");
    expect(screen.queryByLabelText("First name")).toBeNull();
    expect((screen.getByLabelText("Your program") as HTMLInputElement).value).toBe("nurs");
    type("Your program", "Nursing");
    expect((await createAccount())?.[4]).toMatchObject({ program: "Nursing" });
  });

  it("says what was missed and moves to the first missed question", async () => {
    show();
    const first = "Choose student or professional.";
    const second = "Tell us whether you’ve studied at Case Western.";
    press("Continue");
    expect(screen.getByText(first)).toBeTruthy();
    expect(screen.getByText(second)).toBeTruthy();
    await waitFor(() =>
      expect([radio("A student"), radio("A professional")]).toContain(document.activeElement),
    );
    fireEvent.click(radio("A student"));
    press("Continue");
    expect(screen.queryByText(first)).toBeNull();
    await waitFor(() =>
      expect([radio("I’m there now"), radio("I was there before"), radio("No")]).toContain(
        document.activeElement,
      ),
    );
    expect(screen.queryByLabelText("First name")).toBeNull();
  });

  it("turns away someone who never studied at Case, until they pick again", () => {
    show();
    fireEvent.click(radio("A student"));
    fireEvent.click(radio("I’m there now"));
    fireEvent.click(radio("No"));
    expect(screen.getByText("Trove isn’t open to you yet.")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Look around the shelf" }).getAttribute("href")).toBe("/");
    expect(screen.queryByRole("button", { name: "Continue" })).toBeNull();
    expect(screen.queryByRole("combobox")).toBeNull();
    expect(screen.queryByLabelText("First name")).toBeNull();
    fireEvent.click(radio("I was there before"));
    expect(screen.getByRole("button", { name: "Continue" })).toBeTruthy();
    expect(screen.queryByText("Trove isn’t open to you yet.")).toBeNull();
  });

  it("is asked first on the phone's join sheet too", async () => {
    show(<JoinSheet book={{ id: "b1", title: "Night Shifts" } as RequestedBook} onClose={() => {}} />);
    expect(screen.queryByLabelText("First name")).toBeNull();
    fireEvent.click(radio("A student"));
    fireEvent.click(radio("I was there before"));
    expect((await createAccount())?.[4]).toStrictEqual({ role: "student", affiliation: "alumni" });
  });

  it("is not asked again on the interview welcome, which keeps only the résumé", async () => {
    auth.user = { id: "u1", first_name: "Hana", affiliations: ["alumni"], founder: null };
    const save = vi.fn(async () => undefined);
    show(<InterviewPage client={createFakeInterviewClient("Hana", 0)} saveMemberContext={save} />);
    expect(await screen.findByText("A résumé, if you like")).toBeTruthy();
    expect(screen.queryByLabelText("Alumni")).toBeNull();
    expect(screen.queryByLabelText("Class year")).toBeNull();
    press("Start the interview");
    expect(await screen.findByText(/spent years getting good at/)).toBeTruthy();
    expect(save).not.toHaveBeenCalled();
  });

  it("still asks a member who never answered, with no founder box", async () => {
    auth.user = { id: "u2", first_name: "Hana", affiliations: null, founder: null };
    show(<InterviewPage client={createFakeInterviewClient("Hana", 0)} />);
    expect(await screen.findByLabelText("Alumni")).toBeTruthy();
    expect(screen.queryByLabelText("I am a founder")).toBeNull();
  });
});
