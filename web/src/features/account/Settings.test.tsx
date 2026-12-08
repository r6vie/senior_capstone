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
  },
  signOut: vi.fn(),
  refreshUser: vi.fn(),
}));

vi.mock("../../api/client", () => ({ api }));
vi.mock("../auth/AuthProvider", () => ({ useAuth: () => auth }));

const contact = { email: "maya@example.com", linkedin_url: null, phone: null };
const invite = { id: "i1", created_at: "2026-12-02T10:00:00Z", expires_at: "2026-12-16T10:00:00Z" };

beforeEach(() => {
  vi.resetAllMocks();
  auth.user = {
    id: "u1",
    email: "maya@example.com",
    email_notifications: true,
    affiliations: null,
    founder: null,
  };
  api.GET.mockImplementation(async (path: string) => ({ data: path === "/auth/invites" ? [] : contact }));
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
    api.GET.mockImplementation(async (path: string) => ({
      data:
        path === "/auth/invites"
          ? []
          : { ...contact, phone: "216-555-0142", linkedin_url: "https://www.linkedin.com/in/maya" },
    }));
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

  it("says the connection dropped", async () => {
    api.PUT.mockRejectedValue(new TypeError("Failed to fetch"));
    show();
    await waitFor(() => expect(phone().disabled).toBe(false));
    fireEvent.change(phone(), { target: { value: "216-555-0142" } });
    fireEvent.blur(phone());
    expect((await screen.findByRole("alert")).textContent).toContain("couldn't reach Trove");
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

  it("saves the member's place as each box is ticked", async () => {
    api.PUT.mockImplementation(async (_path: string, { body }: { body: unknown }) => ({ data: body }));
    show();
    fireEvent.click(screen.getByLabelText("Current student"));
    await waitFor(() =>
      expect(api.PUT).toHaveBeenLastCalledWith("/auth/me/context", {
        body: { affiliations: ["current_student"], founder: false },
      }),
    );
    fireEvent.click(screen.getByLabelText("I am a founder"));
    await waitFor(() =>
      expect(api.PUT).toHaveBeenLastCalledWith("/auth/me/context", {
        body: { affiliations: ["current_student"], founder: true },
      }),
    );
  });

  it("lets a member say they are not part of CWRU, which clears student and alumni", async () => {
    api.PUT.mockImplementation(async (_path: string, { body }: { body: unknown }) => ({ data: body }));
    show();
    const student = screen.getByLabelText("Current student") as HTMLInputElement;
    const outside = screen.getByLabelText("Not part of CWRU") as HTMLInputElement;
    fireEvent.click(student);
    fireEvent.click(outside);
    expect(student.checked).toBe(false);
    expect(outside.checked).toBe(true);
    await waitFor(() =>
      expect(api.PUT).toHaveBeenLastCalledWith("/auth/me/context", {
        body: { affiliations: ["not_cwru"], founder: false },
      }),
    );
  });

  it("makes an invite link and copies it in one press, with nothing listed", async () => {
    api.POST.mockResolvedValue({ data: { ...invite, link: "http://x/sign-up?invite=tok" } });
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.assign(navigator, { clipboard: { writeText } });
    show();
    expect(screen.getByText("Each link works once and lasts 14 days.")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Copy an invite link" }));
    expect(await screen.findByRole("button", { name: "✓ Copied" })).toBeTruthy();
    expect(api.POST).toHaveBeenCalledWith("/auth/invites");
    expect(writeText).toHaveBeenCalledWith("http://x/sign-up?invite=tok");
    expect(screen.queryByLabelText("Your new link")).toBeNull();
    expect(screen.queryByRole("button", { name: "Cancel" })).toBeNull();
  });

  it("hands the clipboard the request itself where it can, so Safari keeps the press", async () => {
    api.POST.mockResolvedValue({ data: { ...invite, link: "http://x/sign-up?invite=tok" } });
    const write = vi.fn(async (items: { types: string[]; getType: (t: string) => Promise<Blob> }[]) => {
      const blob = await items[0]?.getType("text/plain");
      expect(await blob?.text()).toBe("http://x/sign-up?invite=tok");
    });
    class FakeItem {
      constructor(private parts: Record<string, Promise<Blob>>) {}
      get types() {
        return Object.keys(this.parts);
      }
      getType(type: string) {
        return this.parts[type];
      }
    }
    vi.stubGlobal("ClipboardItem", FakeItem);
    Object.assign(navigator, { clipboard: { write, writeText: vi.fn() } });
    show();
    fireEvent.click(screen.getByRole("button", { name: "Copy an invite link" }));
    expect(await screen.findByRole("button", { name: "✓ Copied" })).toBeTruthy();
    expect(write).toHaveBeenCalledTimes(1);
    vi.unstubAllGlobals();
  });

  it("shows the made link to copy by hand when the clipboard refuses it, without asking to press again", async () => {
    api.POST.mockResolvedValue({ data: { ...invite, link: "http://x/sign-up?invite=tok" } });
    Object.assign(navigator, {
      clipboard: { writeText: vi.fn().mockRejectedValue(new Error("NotAllowed")) },
    });
    show();
    fireEvent.click(screen.getByRole("button", { name: "Copy an invite link" }));
    const link = (await screen.findByLabelText("Your invite link")) as HTMLInputElement;
    expect(link.value).toBe("http://x/sign-up?invite=tok");
    expect(link.readOnly).toBe(true);
    expect(screen.queryByRole("alert")).toBeNull();
    expect(api.POST).toHaveBeenCalledTimes(1);
  });

  it("says why when the link can't be made, in the API's words", async () => {
    api.POST.mockResolvedValue({ error: { detail: "You have 5 open invites. Cancel one or wait." } });
    Object.assign(navigator, { clipboard: { writeText: vi.fn() } });
    show();
    fireEvent.click(screen.getByRole("button", { name: "Copy an invite link" }));
    expect((await screen.findByRole("alert")).textContent).toContain("5 open invites");
    expect(screen.getByRole("button", { name: "Copy an invite link" })).toBeTruthy();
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
