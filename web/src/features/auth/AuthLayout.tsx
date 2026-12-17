import {
  type CSSProperties,
  Fragment,
  type ReactNode,
  useCallback,
  useEffect,
  useId,
  useLayoutEffect,
  useRef,
  useState,
} from "react";
import { Link, useLocation, useNavigationType } from "react-router-dom";
import "./Auth.css";
import { Button } from "../../ui/Button";
import { Wordmark } from "../../ui/Wordmark";
import { AuthBook } from "./AuthBook";
import { JOINING_NAME_KEY } from "./joinReturn";
import { hexToOklch, nearHue, type Oklch } from "./oklch";
import type { RequestedBook } from "./RequestedBook";

// The signed-out pages (AuthUp, approved by Josef 2026-12-07; docs/design/system.md, Additions, "Build handoff: sign
// in and join in the new language"): one paper page. The 3D book stands on a floor of dots in its cover's colour,
// beside the form; the two are one group, centred. On a phone the book has its own band at the top, capped by an ink
// rule, and the form runs below on plain paper.

// The field's label sits above it, under the held book.
const LABEL_ROOM = 36;

export function AuthLayout({
  title,
  line,
  across,
  author,
  requested,
  children,
}: {
  title: string;
  /** The italic line under the title: join's "You are the author…", or sign in's after the session ended. */
  line?: string | null;
  /** The way to the other auth page, in the top bar; left out when the form carries it (joining to ask for a book). */
  /** The top bar's way across to the other form. `off` while a request is out: it dims and can't be followed. */
  across?: { to: string; label: string; state?: unknown; off?: boolean } | null;
  /** The name on the cover. Empty shows where it will go; leave it out for a book with no name yet. */
  author?: string;
  /** The book a visitor asked to check out: it takes the place of the unwritten book. */
  requested?: RequestedBook | null;
  children: ReactNode;
}) {
  // The floor takes the colour on the cover; while the cover is paper between two paintings it holds the last one.
  // It eases there in OKLCH, the short way round the hue wheel, so blue to orange never passes through grey (QC).
  const [floor, setFloor] = useState<Oklch | null>(null);
  const setColour = useCallback((colour: string | null) => {
    const next = colour ? hexToOklch(colour) : null;
    if (next) setFloor((now) => nearHue(now, next));
  }, []);
  const naming = useNaming();
  const page = useRef<HTMLDivElement>(null);
  const column = useRef<HTMLElement>(null);
  // A message box hangs below the column rather than re-centring the group, so the title never jumps (QC): its
  // height, and the form's gap above it, are taken back off the column's foot (Auth.css, desktop).
  useLayoutEffect(() => {
    const box = column.current;
    if (!box) return;
    const form = box.querySelector(".auth-form");
    const gap = form ? Number.parseFloat(getComputedStyle(form).rowGap) || 0 : 0;
    let hanging = 0;
    for (const message of box.querySelectorAll(".auth-form > .auth-m"))
      hanging += message.getBoundingClientRect().height + gap;
    box.style.setProperty("--auth-msgs", `${hanging}px`);
  });
  const navigationType = useNavigationType();
  const { pathname } = useLocation();
  // A new step starts at its top, as AppShell's pages do: Safari scrolls Join up to keep the password field in view,
  // and the confirm step would otherwise open there, its cover under the island. Back and forward keep their place.
  // biome-ignore lint/correctness/useExhaustiveDependencies: the path changing is what scrolls
  useLayoutEffect(() => {
    if (navigationType !== "POP") window.scrollTo(0, 0);
  }, [pathname]);
  // On a phone the keyboard pans the screen; the held book follows the part of the page still in view.
  useEffect(() => {
    const view = window.visualViewport;
    const box = page.current;
    if (!naming || !view || !box) return;
    // Safari scrolls the field to just above the keyboard without knowing the held book covers the top of the screen,
    // so the field being typed in can end up under it: bring it back to just below the book.
    const reveal = () => {
      const field = document.activeElement;
      const band = box.querySelector(".auth-stand");
      if (!(field instanceof HTMLElement) || !field.closest(".auth-names") || !band) return;
      const under = band.getBoundingClientRect().bottom;
      const spot = field.getBoundingClientRect();
      const foot = view.offsetTop + view.height;
      if (spot.top < under + LABEL_ROOM || spot.bottom > foot)
        window.scrollBy(0, spot.top - under - LABEL_ROOM);
    };
    const follow = () => {
      box.style.setProperty("--view-top", `${view.offsetTop}px`);
      reveal();
    };
    // Once the band has shrunk to the book alone, and again as focus moves from one name to the other.
    let frame = requestAnimationFrame(follow);
    const moved = () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(follow);
    };
    view.addEventListener("resize", follow);
    view.addEventListener("scroll", follow);
    document.addEventListener("focusin", moved);
    return () => {
      cancelAnimationFrame(frame);
      view.removeEventListener("resize", follow);
      view.removeEventListener("scroll", follow);
      document.removeEventListener("focusin", moved);
      box.style.removeProperty("--view-top");
    };
  }, [naming]);
  return (
    <div
      className="auth"
      ref={page}
      data-naming={(naming && author !== undefined) || undefined}
      data-floor={floor ? "" : undefined}
      style={
        floor
          ? ({ "--auth-l": floor.l, "--auth-c": floor.c, "--auth-h": floor.h } as CSSProperties)
          : undefined
      }
    >
      <header className="auth-top">
        <Wordmark />
        {across && (
          <Link
            className="auth-across"
            to={across.to}
            state={across.state}
            data-off={across.off || undefined}
            aria-disabled={across.off || undefined}
            tabIndex={across.off ? -1 : undefined}
            onClick={(event) => {
              if (across.off) event.preventDefault();
            }}
          >
            {across.label}
          </Link>
        )}
      </header>
      <div className="auth-band">
        <span className="auth-floor" aria-hidden="true" />
      </div>
      <div className="auth-group">
        <div className="auth-stand">
          <AuthBook author={author} requested={requested} onColour={setColour} />
        </div>
        <main className="auth-form-col" ref={column}>
          <h1 className="auth-title" tabIndex={-1}>
            {title}
          </h1>
          {line && <p className="auth-line">{line}</p>}
          {children}
        </main>
      </div>
    </div>
  );
}

/** One message above the button: an error (a heavy box with an ink disc and "!"), or news (a light box and a ✓). */
export function AuthMessage({ kind = "error", children }: { kind?: "error" | "news"; children: ReactNode }) {
  return (
    <p role={kind === "error" ? "alert" : "status"} className="auth-m" data-kind={kind}>
      <b aria-hidden="true">{kind === "error" ? "!" : "✓"}</b>
      <span>{children}</span>
    </p>
  );
}

/** A quiet action beside the button, underlined. While a request is out it dims and can't be pressed. */
export function QuietLink({
  to,
  state,
  off,
  children,
}: {
  to: string;
  state?: unknown;
  off?: boolean;
  children: ReactNode;
}) {
  return (
    <Link
      to={to}
      state={state}
      className="auth-q"
      data-off={off || undefined}
      aria-disabled={off || undefined}
      tabIndex={off ? -1 : undefined}
      onClick={(event) => {
        if (off) event.preventDefault();
      }}
    >
      {children}
    </Link>
  );
}

export function QuietButton({
  off,
  onClick,
  children,
}: {
  off?: boolean;
  onClick: () => void;
  children: ReactNode;
}) {
  return (
    <button type="button" className="auth-q" data-off={off || undefined} disabled={off} onClick={onClick}>
      {children}
    </button>
  );
}

/** The red button. While its request is out it keeps its size and colour, and three white dots after its label rise in
 *  turn; it can't be pressed again. */
export function AuthSubmit({
  busy,
  disabled,
  children,
}: {
  busy: boolean;
  disabled?: boolean;
  children: ReactNode;
}) {
  return (
    <Button
      type="submit"
      className="auth-b"
      disabled={disabled && !busy}
      aria-busy={busy || undefined}
      onClick={(event) => {
        if (busy) event.preventDefault();
      }}
    >
      {/* The dots hang off the label's end, out of the flow, so a busy button keeps its width. */}
      <span className="auth-b-label">
        {children}
        {busy && (
          <span className="auth-dots" aria-hidden="true">
            <i />
            <i />
            <i />
          </span>
        )}
      </span>
    </Button>
  );
}

/** Whether a name field has the keyboard: on a phone the band then shrinks to the book alone, held under the top
 *  bar, so the name letters onto the cover in view (docs/design/system.md, "Sticky mini cover (join)"). */
function useNaming(): boolean {
  const [naming, setNaming] = useState(false);
  useEffect(() => {
    let timer: ReturnType<typeof setTimeout> | undefined;
    const check = () => setNaming(Boolean(document.activeElement?.closest(".auth-names")));
    // Focus has moved on by the next turn of the loop.
    const later = () => {
      clearTimeout(timer);
      timer = setTimeout(check);
    };
    document.addEventListener("focusin", check);
    document.addEventListener("focusout", later);
    return () => {
      clearTimeout(timer);
      document.removeEventListener("focusin", check);
      document.removeEventListener("focusout", later);
    };
  }, []);
  return naming;
}

/** A password field with a Show link inside it, so the member can check what they typed. */
export function PasswordField({
  label = "Password",
  value,
  onChange,
  autoComplete,
  hint,
}: {
  label?: string;
  value: string;
  onChange: (value: string) => void;
  autoComplete: "new-password" | "current-password";
  hint?: string;
}) {
  const id = useId();
  const hintId = useId();
  const [shown, setShown] = useState(false);
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <span className="auth-pw">
        <input
          id={id}
          type={shown ? "text" : "password"}
          value={value}
          autoComplete={autoComplete}
          aria-describedby={hint ? hintId : undefined}
          onChange={(event) => onChange(event.target.value)}
        />
        <button
          type="button"
          className="auth-show"
          aria-label="Show password"
          aria-pressed={shown}
          onClick={() => setShown((now) => !now)}
        >
          {shown ? "Hide" : "Show"}
        </button>
      </span>
      {hint && (
        <small id={hintId} className="muted">
          {hint}
        </small>
      )}
    </div>
  );
}

// The name joining lettered onto the book, kept for the confirm page so a reload there doesn't lose it. This tab only.
const NAME_KEY = JOINING_NAME_KEY;

export function keepJoiningName(name: string): void {
  try {
    sessionStorage.setItem(NAME_KEY, name);
  } catch {
    // Storage blocked: the confirm page shows the book without the name.
  }
}

export function joiningName(): string | null {
  try {
    return sessionStorage.getItem(NAME_KEY);
  } catch {
    return null;
  }
}

const DIGITS = 6;

/** The emailed code as six boxes, three and three. One real field sits over them, so typing, pasting and the
 *  phone's one-time-code suggestion all work as they would in a plain field. */
/** An address in a sentence: it may wrap only before its @ or a dot, never at a hyphen. A part too long for a line
 *  on its own still wraps rather than run off the page. */
export function Address({ email }: { email: string }) {
  return (
    <strong className="auth-email">
      {email.split(/(?=[@.])/).map((part, index) => (
        // biome-ignore lint/suspicious/noArrayIndexKey: the address's parts, in order
        <Fragment key={index}>
          <wbr />
          <span>{part}</span>
        </Fragment>
      ))}
    </strong>
  );
}

export function CodeField({
  value,
  onChange,
  focusOnShow,
}: {
  value: string;
  onChange: (value: string) => void;
  /** Put the keyboard in the first box as soon as the field appears. */
  focusOnShow?: boolean;
}) {
  const id = useId();
  const [focused, setFocused] = useState(false);
  const field = useRef<HTMLInputElement>(null);
  // biome-ignore lint/correctness/useExhaustiveDependencies: only when the field first appears
  useEffect(() => {
    if (focusOnShow) field.current?.focus();
  }, []);
  const at = Math.min(value.length, DIGITS - 1);
  return (
    <div className="field">
      {/* The six boxes say what they're for; the word is for screen readers (AuthUp). */}
      <label htmlFor={id} className="visually-hidden">
        Code
      </label>
      <span className="auth-code">
        <input
          id={id}
          ref={field}
          className="auth-code-input"
          value={value}
          inputMode="numeric"
          autoComplete="one-time-code"
          onFocus={() => setFocused(true)}
          onBlur={() => setFocused(false)}
          onChange={(event) => onChange(event.target.value.replace(/\D/g, "").slice(0, DIGITS))}
        />
        <span className="auth-digits" aria-hidden="true">
          {Array.from({ length: DIGITS }, (_, index) => (
            <span
              // biome-ignore lint/suspicious/noArrayIndexKey: the code's six fixed places
              key={index}
              data-on={focused && index === at ? true : undefined}
              data-gap={index === DIGITS / 2 ? true : undefined}
            >
              {/* The digit in its own block, so its line box can be trimmed to the figure (a grid's bare text can't be). */}
              <b>{value[index] ?? ""}</b>
            </span>
          ))}
        </span>
      </span>
    </div>
  );
}
