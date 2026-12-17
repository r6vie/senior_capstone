import { act, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AuthProvider, useAuth } from "./AuthProvider";

const api = vi.hoisted(() => ({ GET: vi.fn(), POST: vi.fn(), PUT: vi.fn() }));
const session = vi.hoisted(() => ({ get: vi.fn(() => false), set: vi.fn(), clear: vi.fn() }));

vi.mock("../../api/client", () => ({ api, session, SESSION_ENDED: "trove:session-ended" }));

function Who() {
  const { user, sessionEnded } = useAuth();
  return <p>{user ? "signed in" : sessionEnded ? "session ended" : "signed out"}</p>;
}

function SignOut() {
  const { signOut } = useAuth();
  return (
    <button type="button" onClick={() => signOut()}>
      Sign out
    </button>
  );
}

function Grab({ onSignUp }: { onSignUp: (signUp: ReturnType<typeof useAuth>["signUp"]) => void }) {
  onSignUp(useAuth().signUp);
  return null;
}

describe("AuthProvider", () => {
  beforeEach(() => {
    localStorage.clear();
    api.POST.mockResolvedValue({ data: {}, response: { status: 204 } });
    api.PUT.mockReset();
    api.PUT.mockResolvedValue({ data: {}, response: { status: 200 } });
    api.GET.mockResolvedValue({ data: undefined, response: { status: 401 } });
  });

  it("sends the who-are-you answers with sign-up, as they are", async () => {
    const who = { role: "student", affiliations: ["alumni"], program: "Nursing, BSN" } as const;
    api.POST.mockResolvedValue({ data: { verified: false }, response: { status: 201 } });
    let signUp: ReturnType<typeof useAuth>["signUp"] | undefined;
    render(
      <AuthProvider>
        <Grab onSignUp={(fn) => (signUp = fn)} />
      </AuthProvider>,
    );
    const answers = { ...who, affiliations: [...who.affiliations] };
    await act(async () => void (await signUp?.("Sam", "Lee", "sam@case.edu", "a long passphrase", answers)));
    expect(api.POST).toHaveBeenCalledWith("/auth/signup", {
      body: expect.objectContaining({ who: answers }),
    });
  });

  it("asks the server who is signed in, since the session cookie can't be read", async () => {
    api.GET.mockResolvedValue({ data: { id: "u1" }, response: { status: 200 } });
    render(
      <AuthProvider>
        <Who />
      </AuthProvider>,
    );
    expect(await screen.findByText("signed in")).toBeTruthy();
    expect(api.GET).toHaveBeenCalledWith("/auth/me");
    expect(session.set).toHaveBeenCalled();
  });

  it("sends the browser's time zone when the account holds another, and only then", async () => {
    const zone = Intl.DateTimeFormat().resolvedOptions().timeZone;
    api.GET.mockResolvedValue({
      data: { id: "u-zone", time_zone: "Pacific/Chatham" },
      response: { status: 200 },
    });
    const { unmount } = render(
      <AuthProvider>
        <Who />
      </AuthProvider>,
    );
    await screen.findByText("signed in");
    expect(api.PUT).toHaveBeenCalledWith("/auth/me/time-zone", { body: { time_zone: zone } });
    unmount();

    api.PUT.mockClear();
    api.GET.mockResolvedValue({ data: { id: "u-same", time_zone: zone }, response: { status: 200 } });
    render(
      <AuthProvider>
        <Who />
      </AuthProvider>,
    );
    await screen.findByText("signed in");
    expect(api.PUT).not.toHaveBeenCalled();
  });

  it("clears interview drafts on sign-out, so the next person on this computer can't read them", async () => {
    localStorage.setItem("trove_interview_draft:u1:What do you know?", "half an answer");
    localStorage.setItem("something_else", "kept");
    render(
      <AuthProvider>
        <SignOut />
      </AuthProvider>,
    );

    await act(async () => screen.getByRole("button", { name: "Sign out" }).click());

    expect(localStorage.getItem("trove_interview_draft:u1:What do you know?")).toBeNull();
    expect(localStorage.getItem("something_else")).toBe("kept");
    expect(session.clear).toHaveBeenCalled();
  });

  it("signs out where the member is when the session ends, keeping their unsent drafts", async () => {
    api.GET.mockResolvedValue({ data: { id: "u1" }, response: { status: 200 } });
    localStorage.setItem("trove_interview_draft:u1:What do you know?", "half an answer");
    render(
      <AuthProvider>
        <Who />
      </AuthProvider>,
    );
    expect(await screen.findByText("signed in")).toBeTruthy();

    await act(async () => window.dispatchEvent(new Event("trove:session-ended")));

    expect(screen.getByText("session ended")).toBeTruthy();
    expect(localStorage.getItem("trove_interview_draft:u1:What do you know?")).toBe("half an answer");
  });

  it("a sign-out in another tab since is no ended session", async () => {
    api.GET.mockResolvedValue({ data: { id: "u1" }, response: { status: 200 } });
    render(
      <AuthProvider>
        <Who />
      </AuthProvider>,
    );
    expect(await screen.findByText("signed in")).toBeTruthy();
    // The other tab signed out a moment later, writing to the storage both tabs share.
    localStorage.setItem("trove_signed_out_at", String(Date.now() + 1000));

    await act(async () => window.dispatchEvent(new Event("trove:session-ended")));

    expect(screen.getByText("signed out")).toBeTruthy();
  });
});
