import { type FormEvent, useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { authFormProblem } from "../../api/errors";
import { Button } from "../../ui/Button";
import { TextField } from "../../ui/TextField";
import { JoinAgreement } from "../legal/LegalLinks";
import { keepJoiningName, PasswordField } from "./AuthLayout";
import { useAuth } from "./AuthProvider";
import { forgetJoin, joinDraft, keepJoinDraft, NO_ANSWERS, takeJoinReturn, whoBody } from "./joinReturn";
import { AskRow, type RequestedBook } from "./RequestedBook";
import { WhoCard } from "./WhoCard";
import "./Auth.css";

/** Join, as a sheet over the open book on a phone, for a visitor who asked to check it out (open browsing, Josef
 *  2026-12-06). The book's cover and title head it, then the usual fields; the reader stays under the scrim. After the
 *  code they land on that book's request. */
export function JoinSheet({ book, onClose }: { book: RequestedBook; onClose: () => void }) {
  const { signUp } = useAuth();
  const navigate = useNavigate();
  const panel = useRef<HTMLDivElement>(null);
  const [draft] = useState(joinDraft);
  const [firstName, setFirstName] = useState(draft.firstName);
  const [lastName, setLastName] = useState(draft.lastName);
  const [email, setEmail] = useState(draft.email);
  const [password, setPassword] = useState("");
  const [who, setWho] = useState(draft.who ?? NO_ANSWERS);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // Kept while they read the Terms or the Privacy Policy and come back.
  useEffect(() => keepJoinDraft({ firstName, lastName, email, who }), [firstName, lastName, email, who]);

  // Closed without joining: the kept return goes, so it can't steer a later sign-in.
  const dismiss = useCallback(() => {
    forgetJoin();
    onClose();
  }, [onClose]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      // The reader closes on Escape too; this closes only the sheet.
      event.preventDefault();
      event.stopPropagation();
      dismiss();
    };
    document.addEventListener("keydown", onKey, true);
    return () => document.removeEventListener("keydown", onKey, true);
  }, [dismiss]);

  // Each step starts at its top, on its heading.
  // biome-ignore lint/correctness/useExhaustiveDependencies: the step changing is what moves focus
  useEffect(() => {
    if (panel.current) panel.current.scrollTop = 0;
    panel.current?.querySelector<HTMLElement>("h2")?.focus({ preventScroll: true });
  }, [who.done]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (busy) return;
    const problem = authFormProblem({ firstName, lastName, email, password, newPassword: true });
    if (problem) {
      setError(problem);
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const name = `${firstName.trim()} ${lastName.trim()}`.trim();
      const next = await signUp(firstName, lastName, email, password, whoBody(who));
      keepJoinDraft(null);
      if (next === "verify") {
        keepJoiningName(name);
        navigate(`/verify?email=${encodeURIComponent(email)}`, { state: { name } });
      } else {
        const back = takeJoinReturn();
        forgetJoin();
        navigate(back?.to ?? `/checkouts/new/${encodeURIComponent(book.id)}`);
      }
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Something went wrong.");
      setBusy(false);
    }
  }

  return (
    <div className="join-sheet">
      <button
        type="button"
        className="join-sheet-shade scrim"
        tabIndex={-1}
        aria-hidden="true"
        onClick={dismiss}
      />
      <div
        className="join-sheet-panel"
        ref={panel}
        role="dialog"
        aria-modal="true"
        aria-labelledby="join-sheet-title"
      >
        <span className="join-sheet-grip" aria-hidden="true" />
        <AskRow book={book} />
        {who.done ? (
          <>
            <h2 id="join-sheet-title" className="join-sheet-title" tabIndex={-1}>
              Join Trove to ask.
            </h2>
            <form onSubmit={submit} className="auth-form join-sheet-form">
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
              <TextField label="Email" type="email" value={email} onChange={setEmail} autoComplete="email" />
              <PasswordField
                value={password}
                onChange={setPassword}
                autoComplete="new-password"
                hint="At least 12 characters."
              />
              {error && (
                <p role="alert" className="message message-error">
                  <span>!</span>
                  <span>{error}</span>
                </p>
              )}
              <div className="auth-go">
                <Button type="submit" disabled={busy} aria-busy={busy || undefined}>
                  Create account
                </Button>
                <JoinAgreement />
                <Link to="/sign-in" state={{ joining: true }} className="auth-q">
                  I have an account · Sign in
                </Link>
              </div>
            </form>
          </>
        ) : (
          <WhoCard value={who} onChange={setWho} sheet>
            <Link to="/sign-in" state={{ joining: true }} className="auth-q">
              I have an account · Sign in
            </Link>
          </WhoCard>
        )}
      </div>
    </div>
  );
}
