import { createContext, type ReactNode, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { api, SESSION_ENDED, session } from "../../api/client";
import { errorMessage } from "../../api/errors";
import type { components } from "../../api/schema";
import { clearAllDrafts } from "../interview/AnswerPanel";
import { useTimeZone } from "./useTimeZone";

type User = components["schemas"]["UserResponse"];

// Signing in with the right password before the emailed code is entered (the API answers 403).
export class NeedsVerification extends Error {
  constructor() {
    super("Please confirm your email first.");
  }
}

interface AuthValue {
  user: User | null;
  loading: boolean;
  // The session ended on its own while the app was open (not a sign-out), so sign-in can say so.
  sessionEnded: boolean;
  signIn: (email: string, password: string) => Promise<void>;
  // "verify" when a code was sent to the address; "signed-in" when the account is ready (an invite).
  signUp: (
    firstName: string,
    lastName: string,
    email: string,
    password: string,
    invite?: string,
  ) => Promise<"verify" | "signed-in">;
  verifyEmail: (email: string, code: string) => Promise<void>;
  signOut: () => Promise<void>;
  // Re-reads the account, for pages that change it (settings).
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  // The session is an HttpOnly cookie, so only the server can say whether there is one.
  const [loading, setLoading] = useState(true);
  const [sessionEnded, setSessionEnded] = useState(false);

  // Any call that finds the session gone signs the member out where they are (api/client.ts). Unlike signOut,
  // their unsent drafts stay: they are coming straight back.
  useEffect(() => {
    const ended = () => {
      setUser(null);
      setSessionEnded(true);
      setLoading(false);
    };
    window.addEventListener(SESSION_ENDED, ended);
    return () => window.removeEventListener(SESSION_ENDED, ended);
  }, []);

  const loadUser = useCallback(async () => {
    const { data, response } = await api.GET("/auth/me");
    if (data) session.set();
    else if (response.status === 401) session.clear();
    setUser(data ?? null);
  }, []);

  useEffect(() => {
    loadUser()
      .catch(() => setUser(null))
      .finally(() => setLoading(false));
  }, [loadUser]);

  // The browser's zone is the member's: sent whenever the account holds another (reminder emails read in it).
  useTimeZone(user?.id, user?.time_zone);

  const signIn = useCallback(
    async (email: string, password: string) => {
      const { data, error, response } = await api.POST("/auth/login", { body: { email, password } });
      if (!data) {
        if (response?.status === 403) throw new NeedsVerification();
        throw new Error(errorMessage(error));
      }
      // The server set the session cookie.
      setSessionEnded(false);
      await loadUser();
    },
    [loadUser],
  );

  const signUp = useCallback(
    async (firstName: string, lastName: string, email: string, password: string, invite?: string) => {
      const { data, error } = await api.POST("/auth/signup", {
        body: { first_name: firstName, last_name: lastName, email, password, invite },
      });
      if (!data) throw new Error(errorMessage(error));
      if (!data.verified) return "verify";
      await signIn(email, password);
      return "signed-in";
    },
    [signIn],
  );

  const verifyEmail = useCallback(
    async (email: string, code: string) => {
      const { data, error } = await api.POST("/auth/verify", { body: { email, code } });
      if (!data) throw new Error(errorMessage(error));
      await loadUser();
    },
    [loadUser],
  );

  const signOut = useCallback(async () => {
    // Ends the session on the server and clears the cookie.
    await api.POST("/auth/logout").catch(() => undefined);
    session.clear();
    // Unsent interview answers and edits stay in this browser's storage; on a shared computer the next
    // person shouldn't find them there.
    clearAllDrafts();
    setSessionEnded(false);
    setUser(null);
  }, []);

  const value = useMemo(
    () => ({ user, loading, sessionEnded, signIn, signUp, verifyEmail, signOut, refreshUser: loadUser }),
    [user, loading, sessionEnded, signIn, signUp, verifyEmail, signOut, loadUser],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth must be used inside <AuthProvider>.");
  return value;
}
