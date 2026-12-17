import { type ReactNode, useEffect, useId, useRef, useState } from "react";
import { useLocation } from "react-router-dom";
import { api } from "../../api/client";
import { errorMessage, NO_CONNECTION } from "../../api/errors";
import { Button } from "../../ui/Button";
import { useAuth } from "../auth/AuthProvider";
import { NO_ANSWERS } from "../auth/joinReturn";
import { ProgramField } from "../auth/ProgramField";
import PROGRAMS from "../auth/programs.json";
import { classYears, ROLES, STUDIED } from "../auth/WhoCard";
import { LegalShort } from "../legal/LegalLinks";
import {
  type Affiliation,
  type CwruDetails,
  cwruBody,
  cwruDetailsOf,
  type MemberContext,
} from "./MemberContextFields";
import "./Settings.css";

// Settings, under the book (docs/design/system.md, "Build handoff: your book and settings, one page"): one block, the
// interview's setup card, a row for each part and the account's way out in its sunk foot. Nothing has a Save button:
// a tick or a switch saves when it changes, a field when it's left or after a pause, and "✓ Saved" says so by the
// row's name. Contact details never appear on a book (docs/trove.md §9.1).

/** A field saves after this long without a keystroke. */
const PAUSE_MS = 1000;
/** "✓ Saved", and "✓ Copied", show this long. */
const SHOWN_MS = 2000;

/** How long "✓ Saved" takes to fade (Settings.css). */
const FADE_MS = 400;

type Saved = "on" | "fading" | null;

/** "✓ Saved" for a moment, then it fades; the words stay until the fade has ended. */
function useSaved(): [Saved, () => void] {
  const [saved, setSaved] = useState<Saved>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  useEffect(() => () => clearTimeout(timer.current), []);
  return [
    saved,
    () => {
      setSaved("on");
      clearTimeout(timer.current);
      timer.current = setTimeout(() => {
        setSaved("fading");
        timer.current = setTimeout(() => setSaved(null), FADE_MS);
      }, SHOWN_MS);
    },
  ];
}

/** The sign-in page's error box: white, the heavy line, an ink disc with "!". */
function Problem({ children }: { children: ReactNode }) {
  return (
    <p role="alert" className="set-m">
      <b aria-hidden="true">!</b>
      <span>{children}</span>
    </p>
  );
}

function Row({
  label,
  line,
  saved = null,
  children,
}: {
  label: string;
  line?: string;
  saved?: Saved;
  children: ReactNode;
}) {
  const id = useId();
  return (
    <section className="set-row" aria-labelledby={id}>
      <div className="set-rh">
        <h3 id={id} className="set-k">
          {label}
        </h3>
        <span className="set-saved" role="status" data-on={saved === "on" || undefined}>
          {saved ? "✓ Saved" : ""}
        </span>
        {line && <p>{line}</p>}
      </div>
      <div className="set-rb">{children}</div>
    </section>
  );
}

function Choices({
  question,
  options,
  value,
  onPick,
}: {
  question: string;
  options: typeof ROLES | typeof STUDIED;
  value: string;
  onPick: (value: string) => void;
}) {
  const id = useId();
  return (
    <div className="who-row">
      <span className="who-q" id={id}>
        {question}
      </span>
      <div className="who-choices" role="radiogroup" aria-labelledby={id}>
        {options.map(([option, label]) => (
          <label className="choice who-choice" key={option}>
            <input type="radio" name={id} checked={value === option} onChange={() => onPick(option)} />
            <span>{label}</span>
          </label>
        ))}
      </div>
    </div>
  );
}

/** The signup card's questions and rules (software-factory issue 18), each answer saved as it's given. "No" is never
 *  saved. A member who answered "not part of CWRU" before keeps that until they pick another. */
function PlaceRow() {
  const id = useId();
  const { user, refreshUser } = useAuth();
  const [affiliations, setAffiliations] = useState<Affiliation[]>(user?.affiliations ?? []);
  const [role, setRole] = useState<string>(user?.role ?? "");
  const [pickedNo, setPickedNo] = useState(false);
  // Kept apart, so one save going through doesn't wipe the other's failure.
  const [problem, setProblem] = useState<string | null>(null);
  const [detailsProblem, setDetailsProblem] = useState<string | null>(null);
  const [saved, flash] = useSaved();
  // A new answer's class year range is checked once the answer is saved, not before.
  const yearCheck = useRef(false);
  // What was stored on arrival stays in view while it's edited, even when emptied.
  const [had] = useState(() => ({ school: !!user?.program || !!user?.class_year, city: !!user?.city }));
  // One save at a time, each for the latest choice, so quick presses end where the radios show.
  const latest = useRef<MemberContext | null>(null);
  const saving = useRef(false);

  // City, program and class year: a pick saves at once; typed words on leaving the field or after a pause.
  const [details, setDetails] = useState(() => cwruDetailsOf(user));
  const [notListed, setNotListed] = useState(() => !!user?.program && !PROGRAMS.includes(user.program));
  const ownWords = useRef(notListed);
  // The last program picked or written, saved yet or not.
  const chosenProgram = useRef(details.program);
  const typedDetails = useRef(details);
  const keptDetails = useRef(JSON.stringify(cwruBody(details)));
  const pause = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const savingDetails = useRef(false);
  const detailsAgain = useRef(false);
  useEffect(() => () => clearTimeout(pause.current), []);

  // Someone back at Case after graduating is "there now" (both could be ticked before this).
  const stored = (["current_student", "alumni", "not_cwru"] as const).find((a) => affiliations.includes(a));
  const studied = pickedNo ? "not_cwru" : (stored ?? "");
  // As on the card, "No" and no answer yet ask nothing more, except what's already stored, to see or clear.
  const atCase = studied === "current_student" || studied === "alumni";
  const caseFields = !pickedNo && (atCase || had.school);
  const cityField = !pickedNo && (caseFields || had.city);
  const years = classYears(studied);
  if (details.classYear && !years.includes(details.classYear)) years.push(details.classYear);

  function change(next: CwruDetails) {
    typedDetails.current = next;
    setDetails(next);
    clearTimeout(pause.current);
  }

  function showOwnWords(on: boolean) {
    ownWords.current = on;
    setNotListed(on);
  }

  async function saveDetails() {
    clearTimeout(pause.current);
    if (savingDetails.current) {
      detailsAgain.current = true;
      return;
    }
    // Words in the search box aren't a program until one is picked: they're never sent.
    const { program } = typedDetails.current;
    const chosen = ownWords.current || !program || PROGRAMS.includes(program);
    const body = cwruBody({ ...typedDetails.current, program: chosen ? program : chosenProgram.current });
    // Typed back to what's stored: an earlier failure no longer applies.
    if (JSON.stringify(body) === keptDetails.current) return setDetailsProblem(null);
    savingDetails.current = true;
    const { data, error } = await api
      .PUT("/auth/me/cwru", { body })
      .catch(() => ({ data: undefined, error: NO_CONNECTION }));
    savingDetails.current = false;
    if (!data) setDetailsProblem(errorMessage(error));
    else {
      keptDetails.current = JSON.stringify(body);
      setDetailsProblem(null);
      flash();
      await Promise.resolve(refreshUser()).catch(() => undefined);
    }
    if (detailsAgain.current) {
      detailsAgain.current = false;
      void saveDetails();
    }
  }

  async function save(next: Affiliation[], nextRole: string) {
    // The server keeps at least one affiliation, so a role picked before any waits for it.
    if (next.length === 0) return;
    latest.current = { affiliations: next, ...(nextRole && { role: nextRole as MemberContext["role"] }) };
    if (saving.current) return;
    saving.current = true;
    while (latest.current) {
      const body = latest.current;
      latest.current = null;
      setProblem(null);
      const { data, error } = await api
        .PUT("/auth/me/context", { body })
        .catch(() => ({ data: undefined, error: NO_CONNECTION }));
      if (!data) setProblem(errorMessage(error));
      else if (!latest.current) {
        // A year the new answer can't have is cleared, as on the card.
        const range = classYears(body.affiliations[0] as "current_student" | "alumni");
        const year = typedDetails.current.classYear;
        if (yearCheck.current && year && !range.includes(year)) {
          change({ ...typedDetails.current, classYear: "" });
          void saveDetails();
        }
        yearCheck.current = false;
        // After the check: an answer picked while this waits gets its own.
        flash();
        await Promise.resolve(refreshUser()).catch(() => undefined);
      }
    }
    saving.current = false;
  }

  function pickStudied(value: string) {
    if (value === "not_cwru") return setPickedNo(true);
    setPickedNo(false);
    const next = [value as Affiliation];
    setAffiliations(next);
    if (value !== stored) yearCheck.current = true;
    void save(next, role);
  }

  function leaveProgram() {
    const typed = typedDetails.current.program.trim();
    const listed = PROGRAMS.find((program) => program.toLowerCase() === typed.toLowerCase());
    // Unfinished search words go back to what's saved, so nothing half-typed prints on the book.
    if (listed) change({ ...typedDetails.current, program: listed });
    else if (typed && !ownWords.current) change({ ...typedDetails.current, program: chosenProgram.current });
    chosenProgram.current = typedDetails.current.program;
    showOwnWords(!!typedDetails.current.program && !PROGRAMS.includes(typedDetails.current.program));
    void saveDetails();
  }

  return (
    <Row label="Who you are" saved={pickedNo ? null : saved}>
      <div className="set-who">
        <Choices
          question="Right now I’m"
          options={ROLES}
          value={role}
          onPick={(value) => {
            setRole(value);
            void save(affiliations, value);
          }}
        />
        <Choices
          question="Studied at Case Western Reserve?"
          options={STUDIED}
          value={studied}
          onPick={pickStudied}
        />
        {pickedNo && (
          <div className="set-no" role="status">
            <h4>Trove isn’t open to you yet.</h4>
            <p>Right now it’s only for Case Western Reserve students and alumni. We haven’t saved that.</p>
          </div>
        )}
        {caseFields && (
          <>
            {/* Leaving the whole program control, not moving between its box and "Your program". */}
            {/* biome-ignore lint/a11y/noStaticElementInteractions: it only hears focus leave the controls inside */}
            <div
              onBlur={(event) => {
                if (!event.currentTarget.contains(event.relatedTarget)) leaveProgram();
              }}
            >
              <ProgramField
                value={{ ...NO_ANSWERS, program: details.program, notListed }}
                onChange={(next) => {
                  const program = next.program ?? "";
                  showOwnWords(next.notListed ?? ownWords.current);
                  change({ ...typedDetails.current, program });
                  if (ownWords.current || PROGRAMS.includes(program)) chosenProgram.current = program;
                  if (PROGRAMS.includes(program)) void saveDetails();
                  // "Your program" saves after a pause, like the city; search words don't.
                  else if (ownWords.current && next.notListed === undefined)
                    pause.current = setTimeout(() => void saveDetails(), PAUSE_MS);
                }}
              />
            </div>
            <div className="who-row field">
              <div className="who-q">
                <label htmlFor={`${id}-year`}>Class year</label>
                <small id={`${id}-year-hint`}>Optional. Shown on your book.</small>
              </div>
              <select
                id={`${id}-year`}
                aria-describedby={`${id}-year-hint`}
                className="who-year"
                value={details.classYear}
                onChange={(event) => {
                  change({ ...typedDetails.current, classYear: event.target.value });
                  void saveDetails();
                }}
              >
                <option value="">Choose a year</option>
                {years.map((year) => (
                  <option key={year}>{year}</option>
                ))}
              </select>
            </div>
          </>
        )}
        {cityField && (
          <div className="who-row field">
            <div className="who-q">
              <label htmlFor={`${id}-city`}>Where you live now</label>
              <small id={`${id}-city-hint`}>Optional. Helps people near you.</small>
            </div>
            <input
              id={`${id}-city`}
              aria-describedby={`${id}-city-hint`}
              value={details.city}
              maxLength={120}
              autoComplete="address-level2"
              onChange={(event) => {
                change({ ...typedDetails.current, city: event.target.value });
                pause.current = setTimeout(() => void saveDetails(), PAUSE_MS);
              }}
              onBlur={() => void saveDetails()}
            />
          </div>
        )}
      </div>
      {(problem || detailsProblem) && <Problem>{problem || detailsProblem}</Problem>}
    </Row>
  );
}

function Field({
  label,
  value,
  onChange,
  onBlur,
  autoComplete,
  disabled,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  onBlur: () => void;
  autoComplete: string;
  disabled: boolean;
}) {
  const id = useId();
  return (
    <label htmlFor={id} className="field">
      <span>{label}</span>
      <input
        id={id}
        value={value}
        autoComplete={autoComplete}
        disabled={disabled}
        onChange={(event) => onChange(event.target.value)}
        onBlur={onBlur}
      />
    </label>
  );
}

function ContactRow({ email }: { email: string }) {
  const [linkedin, setLinkedin] = useState("");
  const [phone, setPhone] = useState("");
  const [loaded, setLoaded] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const [saved, flash] = useSaved();
  // What the server has, so leaving a field that didn't change saves nothing.
  const kept = useRef({ linkedin: "", phone: "" });
  const now = useRef({ linkedin: "", phone: "" });
  now.current = { linkedin, phone };
  const pause = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const saving = useRef(false);
  const again = useRef(false);

  useEffect(() => {
    // A response from an earlier request must not overwrite what the member has since typed.
    let stale = false;
    api.GET("/auth/me/contact").then(({ data }) => {
      if (stale) return;
      if (data) {
        const got = { linkedin: data.linkedin_url ?? "", phone: data.phone ?? "" };
        kept.current = got;
        setLinkedin(got.linkedin);
        setPhone(got.phone);
        setLoaded(true);
      } else {
        setProblem("We couldn’t load your contact details. Please refresh.");
      }
    });
    return () => {
      stale = true;
      clearTimeout(pause.current);
    };
  }, []);

  /** `paused`: saved at a pause in typing. A half-typed address or number fails the check, so a refusal then waits:
   *  leaving the field sends it again and shows why. */
  async function save(paused = false) {
    clearTimeout(pause.current);
    if (saving.current) {
      again.current = true;
      return;
    }
    const typed = { linkedin: now.current.linkedin.trim(), phone: now.current.phone.trim() };
    if (typed.linkedin === kept.current.linkedin && typed.phone === kept.current.phone) return;
    saving.current = true;
    const { data, error } = await api
      .PUT("/auth/me/contact", { body: { linkedin_url: typed.linkedin || null, phone: typed.phone || null } })
      .catch(() => ({ data: undefined, error: NO_CONNECTION }));
    saving.current = false;
    // The value stays as typed either way; only what the server keeps is noted.
    if (!data) {
      if (!paused || error === NO_CONNECTION) setProblem(errorMessage(error));
    } else {
      kept.current = { linkedin: data.linkedin_url ?? "", phone: data.phone ?? "" };
      // The API writes a LinkedIn address in one form; the field shows that once the member has left it.
      if (!paused) setLinkedin(kept.current.linkedin);
      setProblem(null);
      flash();
    }
    if (again.current) {
      again.current = false;
      void save();
    }
  }

  function typed(set: (value: string) => void) {
    return (value: string) => {
      set(value);
      clearTimeout(pause.current);
      pause.current = setTimeout(() => void save(true), PAUSE_MS);
    };
  }

  return (
    <Row
      label="Contact details"
      line="Shared only with someone whose checkout you accept, or the author who accepts yours. Never on your book."
      saved={saved}
    >
      <div className="field set-lock">
        <span>Email</span>
        <p className="set-lock-in">
          <span>{email}</span>
          <span className="set-lock-tag">Always shared</span>
        </p>
      </div>
      <div className="set-pair">
        <Field
          label="LinkedIn (optional)"
          value={linkedin}
          onChange={typed(setLinkedin)}
          onBlur={() => void save()}
          autoComplete="url"
          disabled={!loaded}
        />
        <Field
          label="Phone (optional)"
          value={phone}
          onChange={typed(setPhone)}
          onBlur={() => void save()}
          autoComplete="tel"
          disabled={!loaded}
        />
      </div>
      {problem && <Problem>{problem}</Problem>}
    </Row>
  );
}

function EmailRow() {
  const { user, refreshUser } = useAuth();
  const [on, setOn] = useState(user?.email_notifications ?? true);
  const [problem, setProblem] = useState<string | null>(null);
  const [saved, flash] = useSaved();
  const latest = useRef<boolean | null>(null);
  const saving = useRef(false);

  async function change(next: boolean) {
    setOn(next);
    latest.current = next;
    if (saving.current) return;
    saving.current = true;
    while (latest.current !== null) {
      const wanted = latest.current;
      latest.current = null;
      setProblem(null);
      const { data, error } = await api
        .PUT("/auth/me/notifications", { body: { email_notifications: wanted } })
        .catch(() => ({ data: undefined, error: NO_CONNECTION }));
      if (!data) setProblem(errorMessage(error));
      else if (latest.current === null) {
        flash();
        await Promise.resolve(refreshUser()).catch(() => undefined);
      }
    }
    saving.current = false;
  }

  return (
    <Row label="Email" saved={saved}>
      <button
        type="button"
        role="switch"
        className="set-switch"
        aria-checked={on}
        onClick={() => void change(!on)}
      >
        <i aria-hidden="true" />
        <span>Email me about checkouts and messages</span>
      </button>
      {problem && <Problem>{problem}</Problem>}
    </Row>
  );
}

// An invite is just the way in (Josef, 2026-12-07): the site's sign-up link, the same for everyone, with nothing
// made, counted or expiring. If the clipboard refuses it, it shows in a read-only field to copy by hand.
function InviteRow() {
  const [copied, setCopied] = useState(false);
  const [byHand, setByHand] = useState<string | null>(null);
  const field = useRef<HTMLInputElement>(null);
  const copiedTimer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  useEffect(() => () => clearTimeout(copiedTimer.current), []);

  async function copy() {
    const link = `${window.location.origin}/sign-up`;
    setCopied(false);
    setByHand(null);
    try {
      await navigator.clipboard.writeText(link);
      setCopied(true);
      clearTimeout(copiedTimer.current);
      copiedTimer.current = setTimeout(() => setCopied(false), SHOWN_MS);
    } catch {
      setByHand(link);
      requestAnimationFrame(() => field.current?.select());
    }
  }

  return (
    <Row label="Invite an alum">
      <div>
        {/* Both labels share one cell, so the button keeps the longer one's width when it says "✓ Copied". */}
        <Button variant="secondary" className="set-copy" onClick={copy}>
          <span data-on={!copied || undefined} aria-hidden={copied || undefined}>
            Copy an invite link
          </span>
          <span data-on={copied || undefined} aria-hidden={!copied || undefined}>
            ✓ Copied
          </span>
        </Button>
      </div>
      {byHand && (
        <input
          ref={field}
          className="set-link"
          aria-label="Your invite link"
          readOnly
          value={byHand}
          onFocus={(event) => event.currentTarget.select()}
        />
      )}
    </Row>
  );
}

/** The card's sunk foot: Sign out, and Delete your account, whose confirmation opens in the foot itself. */
function Foot({ email }: { email: string }) {
  const { signOut } = useAuth();
  const [deleting, setDeleting] = useState(false);
  const [typed, setTyped] = useState("");
  const [busy, setBusy] = useState(false);
  const [leaving, setLeaving] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const field = useRef<HTMLInputElement>(null);
  const opener = useRef<HTMLButtonElement>(null);
  const typedId = useId();
  const labelId = useId();
  const matches = typed.trim().toLowerCase() === email.toLowerCase();

  useEffect(() => {
    if (deleting) field.current?.focus();
  }, [deleting]);

  async function remove() {
    if (!matches || busy) return;
    setBusy(true);
    setProblem(null);
    const { response, error } = await api
      .DELETE("/auth/me", { body: { email: typed.trim() } })
      .catch(() => ({ response: undefined, error: NO_CONNECTION }));
    if (!response?.ok) {
      setBusy(false);
      return setProblem(errorMessage(error));
    }
    await signOut();
  }

  if (deleting) {
    return (
      <section className="set-foot" data-deleting aria-labelledby={labelId}>
        <form
          className="set-del"
          onSubmit={(event) => {
            event.preventDefault();
            void remove();
          }}
        >
          <h3 id={labelId} className="set-k">
            Delete your account
          </h3>
          <p>
            This removes your account, your book, and your checkouts and meetings, for the other person too.
            It can’t be undone.
          </p>
          <label htmlFor={typedId} className="field">
            <span>Type your email to confirm</span>
            <input
              ref={field}
              id={typedId}
              type="email"
              value={typed}
              autoComplete="off"
              onChange={(event) => setTyped(event.target.value)}
            />
          </label>
          {problem && <Problem>{problem}</Problem>}
          <div className="set-acts">
            <Button
              type="submit"
              variant="secondary"
              aria-disabled={!matches || busy}
              data-off={!matches || undefined}
              aria-busy={busy}
            >
              Delete my account
            </Button>
            <Button
              variant="quiet"
              onClick={() => {
                setDeleting(false);
                setTyped("");
                setProblem(null);
                requestAnimationFrame(() => opener.current?.focus());
              }}
            >
              Keep my account
            </Button>
          </div>
        </form>
      </section>
    );
  }

  return (
    <div className="set-foot">
      <Button
        variant="secondary"
        disabled={leaving}
        aria-busy={leaving}
        onClick={() => {
          setLeaving(true);
          void signOut();
        }}
      >
        Sign out
      </Button>
      <button ref={opener} type="button" className="button button-quiet" onClick={() => setDeleting(true)}>
        Delete your account
      </button>
      <LegalShort className="set-legal" />
    </div>
  );
}

/** Settings, under the book. `/settings` lands here (#settings). */
export function Settings() {
  const { user } = useAuth();
  // `key` is new on every navigation, so choosing Settings again while the address already ends in #settings still
  // brings it back into view.
  const { hash, key } = useLocation();
  const heading = useRef<HTMLHeadingElement>(null);
  const signedIn = Boolean(user);

  // Sent here for Settings: in view, with the keyboard at its heading.
  // biome-ignore lint/correctness/useExhaustiveDependencies: each navigation (key) is a fresh request for Settings.
  useEffect(() => {
    if (hash !== "#settings" || !signedIn) return;
    const frame = requestAnimationFrame(() => {
      heading.current?.scrollIntoView({ block: "start" });
      heading.current?.focus({ preventScroll: true });
    });
    return () => cancelAnimationFrame(frame);
  }, [hash, key, signedIn]);

  if (!user) return null;
  return (
    <section id="settings" className="set" aria-labelledby="settings-heading">
      <h2 id="settings-heading" className="set-title" ref={heading} tabIndex={-1}>
        Settings
      </h2>
      <div className="set-card">
        <div className="set-body">
          <PlaceRow />
          <ContactRow email={user.email} />
          <EmailRow />
          <InviteRow />
        </div>
        <Foot email={user.email} />
      </div>
    </section>
  );
}
