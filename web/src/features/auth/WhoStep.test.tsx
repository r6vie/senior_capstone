// The "Who are you?" card, asked before an account exists, and what the interview welcome then leaves out.
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { createFakeInterviewClient, resetFakeInterview } from "../interview/fakeInterviewClient";
import { InterviewPage } from "../interview/InterviewPage";
import { AuthPage } from "./AuthPage";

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
  auth.refreshUser.mockResolvedValue(undefined);
  localStorage.clear();
  sessionStorage.clear();
  resetFakeInterview();
});

const show = () =>
  render(
    <MemoryRouter>
      <AuthPage mode="sign-up" />
    </MemoryRouter>,
  );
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

/** The answers sign-up is sent with, after Continue and the account form. */
async function createAccount() {
  press("Continue");
  type("First name", "Sam");
  type("Last name", "Lee");
  type(/^Email/, "sam@case.edu");
  type(/^Password/, "a long test passphrase");
  press("Create account");
  await waitFor(() => expect(auth.signUp).toHaveBeenCalled());
  return auth.signUp.mock.calls[0]?.[4];
}

describe("Who are you?", () => {
  it("asks two questions, then the optional details, and sends them with sign-up", async () => {
    show();
    expect(screen.getByRole("heading", { name: "Who are you?" })).toBeTruthy();
    expect(screen.getByRole("radiogroup", { name: "Right now I’m" })).toBeTruthy();
    expect(screen.getByRole("radiogroup", { name: "Studied at Case Western Reserve?" })).toBeTruthy();
    expect(screen.queryByRole("combobox")).toBeNull();
    fireEvent.click(radio("A student"));
    fireEvent.click(radio("I’m there now"));
    pickProgram("computer sci", "Computer Science, BS");
    expect(years()).toEqual(range(2026, 2033));
    type(/^Class year/, "2028");
    type(/^Where you live now/, " Cleveland ");
    expect(await createAccount()).toStrictEqual({
      role: "student",
      affiliations: ["current_student"],
      program: "Computer Science, BS",
      class_year: 2028,
      city: "Cleveland",
    });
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
    expect(await createAccount()).toStrictEqual({
      role: "professional",
      affiliations: ["alumni"],
      program: "Basket Weaving",
    });
  });

  it("picks a program from the keyboard, and Escape closes the list", () => {
    show();
    fireEvent.click(radio("A student"));
    fireEvent.click(radio("I’m there now"));
    fireEvent.focus(program());
    fireEvent.change(program(), { target: { value: "computer science, bs" } });
    fireEvent.keyDown(program(), { key: "ArrowDown" });
    fireEvent.keyDown(program(), { key: "Enter" });
    expect(program().value).toBe("Computer Science, BS");
    expect(screen.queryByRole("listbox")).toBeNull();
    fireEvent.keyDown(program(), { key: "ArrowDown" });
    expect(screen.getByRole("listbox")).toBeTruthy();
    fireEvent.keyDown(program(), { key: "Escape" });
    expect(screen.queryByRole("listbox")).toBeNull();
    // Enter in the list never submitted the card.
    expect(screen.getByRole("heading", { name: "Who are you?" })).toBeTruthy();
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
    expect(await createAccount()).toMatchObject({ program: "Nursing" });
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
    expect(auth.signUp).not.toHaveBeenCalled();
  });
});

describe("the interview welcome after the card", () => {
  const welcome = (member: Record<string, unknown>) => {
    auth.user = { id: "u1", first_name: "Hana", affiliations: ["alumni"], founder: null, ...member };
    const save = vi.fn(async (_details: unknown) => undefined);
    render(
      <MemoryRouter>
        <InterviewPage client={createFakeInterviewClient("Hana", 0)} saveMemberDetails={save} />
      </MemoryRouter>,
    );
    return save;
  };

  it.each(["student", "professional"])("asks a %s only for the résumé, and wipes nothing", async (role) => {
    const save = welcome({ role, city: "Cleveland", program: "MBA", class_year: 2019 });
    expect(await screen.findByText("A résumé, if you like")).toBeTruthy();
    expect(screen.queryByLabelText("City and state")).toBeNull();
    expect(screen.queryByLabelText("Program")).toBeNull();
    expect(screen.queryByLabelText("Class year")).toBeNull();
    press("Start the interview");
    expect(await screen.findByText(/spent years getting good at/)).toBeTruthy();
    for (const [details] of save.mock.calls)
      expect(details).toEqual({ city: "Cleveland", program: "MBA", classYear: "2019" });
  });

  it("does not ask again for details left blank on the card", async () => {
    welcome({ role: "student", city: null, program: null, class_year: null });
    expect(await screen.findByText("A résumé, if you like")).toBeTruthy();
    expect(screen.queryByLabelText("City and state")).toBeNull();
    expect(screen.queryByLabelText("Program")).toBeNull();
    expect(screen.queryByLabelText("Class year")).toBeNull();
  });

  it.each([null, undefined])("still asks a member whose role is %s", async (role) => {
    welcome({ role });
    expect(await screen.findByLabelText("City and state")).toBeTruthy();
    expect(screen.getByLabelText("Program")).toBeTruthy();
    expect(screen.getByLabelText("Class year")).toBeTruthy();
    expect(screen.getByText("A résumé, if you like")).toBeTruthy();
  });
});
