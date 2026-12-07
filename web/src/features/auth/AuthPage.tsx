import { type FormEvent, useEffect, useState } from "react";
import { Link, type Location, useLocation, useNavigate, useSearchParams } from "react-router-dom";
import { api } from "../../api/client";
import { errorMessage } from "../../api/errors";
import { Button } from "../../ui/Button";
import { PageLoading } from "../../ui/Loading";
import { TextField } from "../../ui/TextField";
import { usePageTitle } from "../../ui/usePageTitle";
import { AuthLayout, keepJoiningName, PasswordField } from "./AuthLayout";
import { NeedsVerification, useAuth } from "./AuthProvider";
import { forgetJoin, joinReturn, markFinishLater, takeJoinReturn } from "./joinReturn";
import { useRequestedBook } from "./RequestedBook";

type Invite = { inviter: string } | { problem: string } | null;

export function AuthPage({ mode }: { mode: "sign-in" | "sign-up" }) {
  usePageTitle(mode === "sign-up" ? "Join" : "Sign in");
  const { signIn, signUp } = useAuth();
  const navigate = useNavigate();
  // Sent here from a page (RequireAuth): go back to it after signing in.
  // `joining`: sent to sign in from the join page or sheet, so the book or search they joined for still counts.
  const arrival = useLocation().state as {
    from?: Location;
    sessionEnded?: boolean;
    joining?: boolean;
  } | null;
  const back = arrival?.from ? `${arrival.from.pathname}${arrival.from.search}${arrival.from.hash}` : "/";
  const [params] = useSearchParams();
  const invite = params.get("invite");
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [inviteCheck, setInviteCheck] = useState<Invite>(null);
  const signingUp = mode === "sign-up";
  // Only joining uses the kept return; a plain sign-in never lands on an abandoned join's book (QC 2026-12-06).
  const joining = signingUp || Boolean(arrival?.joining);
  // A visitor who asked to check out a book: it heads the page, and they land on its request.
  const [requestedId] = useState(() => {
    const next = joining ? joinReturn() : null;
    return next?.kind === "checkout" ? next.bookId : null;
  });
  const requested = useRequestedBook(requestedId);

  /** Signed in: back to the page that sent them here, else where joining was for, else (joining) the interview. */
  function land() {
    if (arrival?.from) return navigate(back);
    const next = joining ? takeJoinReturn() : null;
    forgetJoin();
    if (next) return navigate(next.to, { state: next.state });
    if (!signingUp) return navigate("/");
    markFinishLater(true);
    navigate("/interview");
  }

  // Say who the link came from, or why it won't work, before the person fills anything in.
  useEffect(() => {
    if (!signingUp || !invite) return;
    let stale = false;
    api.POST("/auth/invites/check", { body: { invite } }).then(({ data, error: problem }) => {
      if (stale) return;
      setInviteCheck(data ? { inviter: data.inviter_name } : { problem: errorMessage(problem) });
    });
    return () => {
      stale = true;
    };
  }, [signingUp, invite]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      let next = "signed-in";
      if (signingUp) next = await signUp(firstName, lastName, email, password, invite ?? undefined);
      else await signIn(email, password);
      // The confirm page keeps the name on the book: it travels in the navigation and this tab's storage, not the
      // address.
      if (next === "verify") {
        keepJoiningName(`${firstName.trim()} ${lastName.trim()}`.trim());
        navigate(`/verify?email=${encodeURIComponent(email)}`, {
          state: { name: `${firstName.trim()} ${lastName.trim()}`.trim() },
        });
      } else land();
    } catch (caught) {
      // Signed up earlier but never confirmed: that code may be long gone, so the confirm page sends a fresh one.
      if (caught instanceof NeedsVerification)
        navigate(`/verify?email=${encodeURIComponent(email)}`, { state: { sendCode: true, joining } });
      else setError(caught instanceof Error ? caught.message : "Something went wrong.");
    } finally {
      setBusy(false);
    }
  }

  if (requested === undefined) return <PageLoading />;
  return (
    <AuthLayout
      caption={signingUp ? "Join" : "Sign in"}
      title={signingUp ? (requested ? "Join Trove to ask." : "Join Trove.") : "Welcome back."}
      requested={requested}
      // Signing in has no line over the book (Josef, 2026-12-02), unless there's news: the session ended.
      voice={
        signingUp
          ? "You are the author of the book you haven’t written yet."
          : arrival?.sessionEnded
            ? "Your session ended. Sign in to pick up where you left off."
            : undefined
      }
      // Joining to ask for a book, Sign in sits beside Create account, as on the phone's join sheet (open browsing).
      across={
        signingUp
          ? requested
            ? null
            : // Still joining: the search words (or book) they joined for survive signing in instead.
              { to: "/sign-in", label: "Sign in", state: { joining: true } }
          : { to: "/sign-up", label: "Create an account" }
      }
      author={signingUp ? `${firstName.trim()} ${lastName.trim()}`.trim() : undefined}
      invitedBy={inviteCheck && "inviter" in inviteCheck ? inviteCheck.inviter : null}
    >
      {signingUp && inviteCheck && "problem" in inviteCheck && (
        <p role="alert" className="message message-error">
          <span>!</span>
          <span>{`${inviteCheck.problem} You can still sign up without it.`}</span>
        </p>
      )}
      <form onSubmit={submit} className="auth-form">
        {signingUp && (
          <div className="auth-names">
            <TextField
              label="First name"
              value={firstName}
              onChange={setFirstName}
              autoComplete="given-name"
              autoCorrect="off"
              spellCheck={false}
            />
            <TextField
              label="Last name"
              value={lastName}
              onChange={setLastName}
              autoComplete="family-name"
              autoCorrect="off"
              spellCheck={false}
            />
          </div>
        )}
        <TextField label="Email" type="email" value={email} onChange={setEmail} autoComplete="email" />
        <PasswordField
          value={password}
          onChange={setPassword}
          autoComplete={signingUp ? "new-password" : "current-password"}
          hint={signingUp ? "At least 12 characters." : undefined}
        />
        {error && (
          <p role="alert" className="message message-error">
            <span>!</span>
            <span>{error}</span>
          </p>
        )}
        <div className="auth-go">
          <Button type="submit" disabled={busy} aria-busy={busy || undefined}>
            {signingUp ? "Create account" : "Sign in"}
          </Button>
          {signingUp && requested && (
            <Link to="/sign-in" state={{ joining: true }} className="button button-quiet">
              I have an account · Sign in
            </Link>
          )}
          {!signingUp && (
            <Link to="/reset-password" state={{ email: email.trim() }} className="button button-quiet">
              Forgot your password?
            </Link>
          )}
        </div>
      </form>
    </AuthLayout>
  );
}
