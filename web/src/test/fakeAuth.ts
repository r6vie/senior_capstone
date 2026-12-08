import type { components } from "../api/schema";
import type { Unreachable } from "../features/auth/AuthProvider";

// For tests of pages that only read who is looking: mock useAuth with `fakeAuth.value` (vi.mock of
// features/auth/AuthProvider), and call `signedOut()` for a visitor. Each test file resets it with `signedIn()`.

type User = components["schemas"]["UserResponse"];

export const MEMBER: User = {
  id: "member-1",
  first_name: "Ada",
  last_name: "Lovelace",
  full_name: "Ada Lovelace",
  email: "ada@example.com",
  email_notifications: true,
  affiliations: ["alumni"],
  founder: false,
  verified: true,
  created_at: "2026-01-01T00:00:00Z",
};

const reject = () => Promise.reject(new Error("Not in this test."));

function value(user: User | null) {
  return {
    user,
    loading: false,
    unreachable: null as Unreachable | null,
    unsure: false,
    retry: () => Promise.resolve(),
    sessionEnded: false,
    signIn: reject,
    signUp: reject,
    verifyEmail: reject,
    signOut: () => Promise.resolve(),
    refreshUser: () => Promise.resolve(),
  };
}

export const fakeAuth = { value: value(MEMBER) };

export function signedIn(): void {
  fakeAuth.value = value(MEMBER);
}

export function signedOut(): void {
  fakeAuth.value = value(null);
}

/** The account check failed for a reason other than a 401 (a 5xx, no connection): maybe a member, maybe not. */
export function unsure(): void {
  fakeAuth.value = {
    ...value(null),
    unsure: true,
    unreachable: { kind: "broke", ref: null, retryAfterMs: null },
  };
}
