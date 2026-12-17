import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { Settings } from "./Settings";

const api = vi.hoisted(() => ({ GET: vi.fn(), PUT: vi.fn(), POST: vi.fn(), DELETE: vi.fn() }));
const auth = vi.hoisted(() => ({
  user: {
    id: "u1",
    email: "maya@example.com",
    email_notifications: true,
    affiliations: null as ("current_student" | "alumni" | "not_cwru")[] | null,
    founder: null as boolean | null,
    city: null as string | null,
    program: null as string | null,
    class_year: null as number | null,
    role: null as "student" | "professional" | null,
  },
  signOut: vi.fn(),
  refreshUser: vi.fn(),
}));

vi.mock("../../api/client", () => ({ api }));
vi.mock("../auth/AuthProvider", () => ({ useAuth: () => auth }));

const contact = { email: "maya@example.com", linkedin_url: null, phone: null };

beforeEach(() => {
  vi.resetAllMocks();
  auth.user = {
    id: "u1",
    email: "maya@example.com",
    email_notifications: true,
    affiliations: null,
    founder: null,
    city: null,
    program: null,
    class_year: null,
    role: null,
  };
  api.GET.mockResolvedValue({ data: contact });
});

afterEach(() => {
  vi.useRealTimers();
});

function show() {
  render(
    <MemoryRouter>
      <Settings />
    </MemoryRouter>,
  );
}

const phone = () => screen.getByLabelText("Phone (optional)") as HTMLInputElement;

describe("Settings", () => {
  it("has no Save buttons, and the sign-in email is a locked field, always shared", async () => {
    api.GET.mockResolvedValue({
      data: { ...contact, phone: "216-555-0142", linkedin_url: "https://www.linkedin.com/in/maya" },
    });
    show();
    expect(screen.getByRole("heading", { name: "Settings" })).toBeTruthy();
    expect(screen.getByText("Always shared")).toBeTruthy();
    expect(screen.getByText("maya@example.com")).toBeTruthy();
    expect(await screen.findByDisplayValue("216-555-0142")).toBeTruthy();
    expect(screen.queryByRole("button", { name: /save/i })).toBeNull();
  });

  it("saves a field when it is left, sending a cleared field as nothing, and says so", async () => {
    api.PUT.mockResolvedValue({ data: { ...contact, phone: "216-555-0142" } });
    show();
    await waitFor(() => expect(phone().disabled).toBe(false));
    fireEvent.change(phone(), { target: { value: "216-555-0142" } });
    fireEvent.blur(phone());
    expect(api.PUT).toHaveBeenCalledWith("/auth/me/contact", {
      body: { linkedin_url: null, phone: "216-555-0142" },
    });
    expect(await screen.findByText("✓ Saved")).toBeTruthy();
  });

  it("saves a field after a pause in typing, and not again for leaving it unchanged", async () => {
    api.PUT.mockResolvedValue({ data: { ...contact, phone: "216-555-0142" } });
    show();
    await waitFor(() => expect(phone().disabled).toBe(false));
    vi.useFakeTimers();
    fireEvent.change(phone(), { target: { value: "216-555-0142" } });
    expect(api.PUT).not.toHaveBeenCalled();
    await act(async () => {
      vi.advanceTimersByTime(1000);
    });
    expect(api.PUT).toHaveBeenCalledTimes(1);
    fireEvent.blur(phone());
    expect(api.PUT).toHaveBeenCalledTimes(1);
  });

  it("keeps the value as typed and shows the reason when a detail is refused", async () => {
    api.PUT.mockResolvedValue({ error: { detail: "Enter a phone number with 7 to 15 digits." } });
    show();
    await waitFor(() => expect(phone().disabled).toBe(false));
    fireEvent.change(phone(), { target: { value: "12" } });
    fireEvent.blur(phone());
    expect((await screen.findByRole("alert")).textContent).toContain("7 to 15 digits");
    expect(phone().value).toBe("12");
  });

  it("holds a refusal from a pause in typing until the field is left", async () => {
    api.PUT.mockResolvedValue({ error: { detail: "Use the link to your LinkedIn profile." } });
    show();
    const linkedin = screen.getByLabelText("LinkedIn (optional)") as HTMLInputElement;
    await waitFor(() => expect(linkedin.disabled).toBe(false));
    vi.useFakeTimers();
    fireEvent.change(linkedin, { target: { value: "linkedin.com/in/ma" } });
    await act(async () => {
      vi.advanceTimersByTime(1000);
    });
    expect(api.PUT).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole("alert")).toBeNull();
    vi.useRealTimers();
    fireEvent.blur(linkedin);
    expect((await screen.findByRole("alert")).textContent).toContain("LinkedIn profile");
  });

  it("shows the address as the API keeps it once the field is left", async () => {
    api.PUT.mockResolvedValue({ data: { ...contact, linkedin_url: "https://www.linkedin.com/in/maya" } });
    show();
    const linkedin = screen.getByLabelText("LinkedIn (optional)") as HTMLInputElement;
    await waitFor(() => expect(linkedin.disabled).toBe(false));
    fireEvent.change(linkedin, { target: { value: "linkedin.com/in/maya" } });
    fireEvent.blur(linkedin);
    await waitFor(() => expect(linkedin.value).toBe("https://www.linkedin.com/in/maya"));
  });

  it("keeps ✓ Saved's words until its fade has ended", async () => {
    api.PUT.mockResolvedValue({ data: { ...contact, phone: "216-555-0142" } });
    show();
    await waitFor(() => expect(phone().disabled).toBe(false));
    vi.useFakeTimers();
    fireEvent.change(phone(), { target: { value: "216-555-0142" } });
    fireEvent.blur(phone());
    await act(async () => {
      await Promise.resolve();
    });
    const saved = screen.getByText("✓ Saved");
    await act(async () => {
      vi.advanceTimersByTime(2000);
    });
    expect(saved.hasAttribute("data-on")).toBe(false);
    expect(saved.textContent).toBe("✓ Saved");
    await act(async () => {
      vi.advanceTimersByTime(400);
    });
    expect(saved.textContent).toBe("");
  });

  it("says the connection dropped", async () => {
    api.PUT.mockRejectedValue(new TypeError("Failed to fetch"));
    show();
    await waitFor(() => expect(phone().disabled).toBe(false));
    fireEvent.change(phone(), { target: { value: "216-555-0142" } });
    fireEvent.blur(phone());
    expect((await screen.findByRole("alert")).textContent).toContain("couldn’t reach Trove");
  });

  it("turns email notifications off with the switch, at once", async () => {
    api.PUT.mockResolvedValue({ data: { email_notifications: false } });
    show();
    const toggle = screen.getByRole("switch", { name: "Email me about checkouts and messages" });
    fireEvent.click(toggle);
    expect(toggle.getAttribute("aria-checked")).toBe("false");
    expect(api.PUT).toHaveBeenCalledWith("/auth/me/notifications", { body: { email_notifications: false } });
    await waitFor(() => expect(auth.refreshUser).toHaveBeenCalled());
  });

  it("has no founder checkbox", () => {
    show();
    expect(screen.queryByLabelText("I am a founder")).toBeNull();
  });

  const radio = (name: string) => screen.getByRole("radio", { name }) as HTMLInputElement;
  const pick = (name: string) => fireEvent.click(radio(name));
  const program = () => screen.getByRole("combobox", { name: "Program" }) as HTMLInputElement;
  const year = () => screen.getByLabelText("Class year") as HTMLSelectElement;
  const echo = () =>
    api.PUT.mockImplementation(async (_path: string, { body }: { body: unknown }) => ({ data: body }));
  const sent = (path: string, body: unknown) =>
    waitFor(() => expect(api.PUT).toHaveBeenCalledWith(path, { body }));

  it("asks Who you are with radios, showing a stored two-value answer as there now, saving nothing", () => {
    echo();
    auth.user = { ...auth.user, affiliations: ["current_student", "alumni"], role: "student" };
    show();
    expect(screen.getByRole("region", { name: "Who you are" })).toBeTruthy();
    expect(screen.getByRole("radiogroup", { name: "Right now I’m" })).toBeTruthy();
    expect(screen.getByRole("radiogroup", { name: "Studied at Case Western Reserve?" })).toBeTruthy();
    expect(screen.queryByRole("checkbox")).toBeNull();
    expect([radio("A student").checked, radio("I’m there now").checked]).toEqual([true, true]);
    expect(api.PUT).not.toHaveBeenCalled();
    pick("A professional");
    expect(api.PUT).toHaveBeenCalledWith("/auth/me/context", {
      body: { affiliations: ["current_student", "alumni"], role: "professional" },
    });
  });

  it("holds a role until the first affiliation, and shows the fields only then", async () => {
    echo();
    show();
    expect(screen.queryByLabelText("Class year")).toBeNull();
    expect(screen.queryByRole("combobox")).toBeNull();
    expect(screen.queryByLabelText("Where you live now")).toBeNull();
    pick("A student");
    expect(api.PUT).not.toHaveBeenCalled();
    pick("I’m there now");
    await sent("/auth/me/context", { affiliations: ["current_student"], role: "student" });
    expect(program()).toBeTruthy();
    expect(year()).toBeTruthy();
    expect(screen.getByLabelText("Where you live now")).toBeTruthy();
  });

  it("leaves out an unknown role, and clears a class year the new answer can't have", async () => {
    echo();
    auth.user = { ...auth.user, affiliations: ["alumni"], city: "Akron", class_year: 2019 };
    show();
    pick("I’m there now");
    await sent("/auth/me/context", { affiliations: ["current_student"] });
    await sent("/auth/me/cwru", { city: "Akron", program: null, class_year: null });
    expect(year().value).toBe("");
    const now = new Date().getFullYear();
    expect([...year().options].slice(1).map((o) => Number(o.value))).toEqual(
      Array.from({ length: 8 }, (_, i) => now + i),
    );
  });

  it("saves nothing for No, and hides only fields with nothing stored", () => {
    echo();
    show();
    pick("I’m there now");
    api.PUT.mockClear();
    pick("No");
    expect(screen.getByText("Trove isn’t open to you yet.")).toBeTruthy();
    expect(screen.getByText(/We haven’t saved that\./)).toBeTruthy();
    expect(screen.queryByLabelText("Class year")).toBeNull();
    expect(api.PUT).not.toHaveBeenCalled();
  });

  it("keeps a stored not_cwru member's answer and details in view", () => {
    auth.user = { ...auth.user, affiliations: ["not_cwru"], city: "Akron" };
    show();
    expect(radio("No").checked).toBe(true);
    expect(screen.queryByText("Trove isn’t open to you yet.")).toBeNull();
    expect((screen.getByLabelText("Where you live now") as HTMLInputElement).value).toBe("Akron");
  });

  it("keeps a stored year and unlisted program, and saves a picked program at once", async () => {
    echo();
    auth.user = { ...auth.user, affiliations: ["alumni"], program: "Alchemy", class_year: 1920 };
    show();
    expect(year().value).toBe("1920");
    expect(program().value).toBe("Not listed");
    expect((screen.getByLabelText("Your program") as HTMLInputElement).value).toBe("Alchemy");
    fireEvent.focus(program());
    fireEvent.click(screen.getByRole("option", { name: "Nursing, BSN" }));
    await sent("/auth/me/cwru", { city: null, program: "Nursing, BSN", class_year: 1920 });
    expect(screen.queryByLabelText("Your program")).toBeNull();
  });

  it("never saves unfinished search words, and puts the saved program back", async () => {
    echo();
    vi.useFakeTimers();
    auth.user = { ...auth.user, affiliations: ["alumni"], program: "Nursing, BSN" };
    show();
    fireEvent.focus(program());
    fireEvent.change(program(), { target: { value: "eng" } });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(2000);
      fireEvent.blur(program());
    });
    expect(program().value).toBe("Nursing, BSN");
    expect(api.PUT).not.toHaveBeenCalled();
  });

  it("saves Your program after a pause", async () => {
    echo();
    vi.useFakeTimers();
    auth.user = { ...auth.user, affiliations: ["alumni"], program: "Alchemy" };
    show();
    fireEvent.change(screen.getByLabelText("Your program"), { target: { value: "Astrobiology" } });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(2000);
    });
    expect(api.PUT).toHaveBeenCalledWith("/auth/me/cwru", {
      body: { city: null, program: "Astrobiology", class_year: null },
    });
  });

  it("clears a year when its answer saves, never after a later answer", async () => {
    echo();
    let reload = () => {};
    auth.refreshUser.mockImplementationOnce(
      () =>
        new Promise<void>((done) => {
          reload = done;
        }),
    );
    auth.user = { ...auth.user, affiliations: ["alumni"], class_year: 2019 };
    show();
    await act(async () => {
      pick("I’m there now");
    });
    // Cleared while its own answer is still the one showing, before the reload comes back.
    expect(year().value).toBe("");
    api.PUT.mockClear();
    await act(async () => {
      pick("I was there before");
      reload();
    });
    expect(api.PUT.mock.calls.map(([path]) => path)).toEqual(["/auth/me/context"]);
  });

  it("keeps a just-picked program when a search is abandoned before the save returns", async () => {
    api.PUT.mockReturnValue(new Promise(() => {}));
    auth.user = { ...auth.user, affiliations: ["alumni"], program: "Nursing, BSN" };
    show();
    fireEvent.focus(program());
    fireEvent.change(program(), { target: { value: "Accounting, BS" } });
    fireEvent.change(program(), { target: { value: "zz" } });
    await act(async () => {
      fireEvent.blur(program());
    });
    expect(program().value).toBe("Accounting, BS");
  });

  it("keeps the class year when saving the new answer fails", async () => {
    api.PUT.mockResolvedValue({ data: undefined, error: { detail: "No." } });
    auth.user = { ...auth.user, affiliations: ["alumni"], class_year: 2019 };
    show();
    await act(async () => {
      pick("I’m there now");
    });
    expect(screen.getByRole("alert")).toBeTruthy();
    expect(api.PUT).toHaveBeenCalledTimes(1);
  });

  it("copies the plain sign-up link, as often as asked, with no API call", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.assign(navigator, { clipboard: { writeText } });
    show();
    const copy = screen.getByRole("button", { name: "Copy an invite link" });
    fireEvent.click(copy);
    expect(await screen.findByRole("button", { name: "✓ Copied" })).toBeTruthy();
    fireEvent.click(copy);
    await waitFor(() => expect(writeText).toHaveBeenCalledTimes(2));
    expect(writeText).toHaveBeenCalledWith(`${window.location.origin}/sign-up`);
    expect(api.POST).not.toHaveBeenCalled();
    expect(screen.queryByText(/14 days/)).toBeNull();
  });

  it("keeps both labels in the button, so it keeps its width on ✓ Copied", async () => {
    Object.assign(navigator, { clipboard: { writeText: vi.fn().mockResolvedValue(undefined) } });
    show();
    const copy = screen.getByRole("button", { name: "Copy an invite link" });
    fireEvent.click(copy);
    await screen.findByRole("button", { name: "✓ Copied" });
    expect(copy.textContent).toContain("Copy an invite link");
  });

  it("shows the link to copy by hand when the clipboard refuses it", async () => {
    Object.assign(navigator, {
      clipboard: { writeText: vi.fn().mockRejectedValue(new Error("NotAllowed")) },
    });
    show();
    fireEvent.click(screen.getByRole("button", { name: "Copy an invite link" }));
    const link = (await screen.findByLabelText("Your invite link")) as HTMLInputElement;
    expect(link.value).toBe(`${window.location.origin}/sign-up`);
    expect(link.readOnly).toBe(true);
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("signs out from the foot", () => {
    show();
    fireEvent.click(screen.getByRole("button", { name: "Sign out" }));
    expect(auth.signOut).toHaveBeenCalled();
  });

  it("opens the delete confirmation in the foot, and deletes only once the email is typed", async () => {
    api.DELETE.mockResolvedValue({ response: { ok: true } });
    show();
    fireEvent.click(screen.getByRole("button", { name: "Delete your account" }));
    const typed = screen.getByLabelText("Type your email to confirm");
    const remove = screen.getByRole("button", { name: "Delete my account" });
    expect(remove.getAttribute("aria-disabled")).toBe("true");
    fireEvent.click(remove);
    expect(api.DELETE).not.toHaveBeenCalled();

    fireEvent.change(typed, { target: { value: "Maya@Example.com" } });
    expect(remove.getAttribute("aria-disabled")).toBe("false");
    fireEvent.click(remove);
    expect(api.DELETE).toHaveBeenCalledWith("/auth/me", { body: { email: "Maya@Example.com" } });
    await waitFor(() => expect(auth.signOut).toHaveBeenCalled());
  });

  it("keeps the account, closing the confirmation", () => {
    show();
    fireEvent.click(screen.getByRole("button", { name: "Delete your account" }));
    fireEvent.click(screen.getByRole("button", { name: "Keep my account" }));
    expect(screen.queryByLabelText("Type your email to confirm")).toBeNull();
    expect(screen.getByRole("button", { name: "Delete your account" })).toBeTruthy();
  });

  it("stays signed in when deleting fails", async () => {
    api.DELETE.mockResolvedValue({ response: { ok: false }, error: { detail: "Please sign in again." } });
    show();
    fireEvent.click(screen.getByRole("button", { name: "Delete your account" }));
    fireEvent.change(screen.getByLabelText("Type your email to confirm"), {
      target: { value: "maya@example.com" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Delete my account" }));
    expect((await screen.findByRole("alert")).textContent).toContain("Please sign in again.");
    expect(auth.signOut).not.toHaveBeenCalled();
  });
});
