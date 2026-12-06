import {
  type CSSProperties,
  type ReactNode,
  useEffect,
  useId,
  useLayoutEffect,
  useRef,
  useState,
} from "react";
import { Link, useLocation, useNavigationType } from "react-router-dom";
import "./Auth.css";
import { Wordmark } from "../../ui/Wordmark";
import { JOINING_NAME_KEY } from "./joinReturn";
import { type CoverInks, PaintingCover } from "./PaintingCover";
import { AskHalf, type RequestedBook } from "./RequestedBook";

// The signed-out pages (StartJoin, approved by Josef 2026-11-23): your unwritten book on one side and the form on the
// other. The left half is the dot ground with the Librarian's line in a caption box and a white book standing on a
// shelf; joining letters the member's name onto its cover as they type it. An invite is a library card behind the book.
// On a phone the book stands on a short dot band above the form.

// The field's label sits above it, under the held book.
const LABEL_ROOM = 36;

export function AuthLayout({
  caption,
  title,
  voice,
  across,
  author,
  invitedBy,
  requested,
  children,
}: {
  /** The short label above the title, e.g. "Sign in". */
  caption: string;
  title: string;
  /** The Librarian's line, in the caption box over the book. */
  voice?: string;
  /** The one link to the other signed-out page, top right. */
  /** The way to the other auth page, in the top bar; left out when the form carries it (joining to ask for a book). */
  across?: { to: string; label: string; state?: unknown } | null;
  /** The name on the white cover. Empty shows where it will go; leave it out for a book with no name yet. */
  author?: string;
  /** Who sent the invite link this member came from. */
  invitedBy?: string | null;
  /** The book a visitor asked to check out: it takes the place of the unwritten book. */
  requested?: RequestedBook | null;
  children: ReactNode;
}) {
  // How the title and the name are set over the painting cover: the cover's own ink, or a knockout, over dark paint.
  const [inks, setInks] = useState<CoverInks>({ title: null, knockout: false });
  const naming = useNaming();
  const page = useRef<HTMLDivElement>(null);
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
      const band = box.querySelector(".auth-l");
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
    <div className="auth" ref={page} data-naming={(naming && author !== undefined) || undefined}>
      <header className="auth-top">
        <Wordmark />
        {across && (
          <Link className="auth-across" to={across.to} state={across.state}>
            {across.label}
          </Link>
        )}
      </header>
      <div className="auth-split">
        {requested ? (
          <AskHalf book={requested} />
        ) : (
          <section className="auth-l">
            {voice && (
              <div className="auth-cap">
                <p>{voice}</p>
              </div>
            )}
            <div className="auth-stage">
              {invitedBy && (
                <p className="auth-card">
                  <span className="auth-card-k">Invited by</span>
                  <span className="auth-card-v">{invitedBy}</span>
                  <span className="auth-card-r" aria-hidden="true" />
                  <span className="auth-card-r" aria-hidden="true" />
                </p>
              )}
              <span className="auth-book" aria-hidden="true">
                {/* The blank book paints itself in watercolour, one cover after another (board StartPaint). */}
                <span className="auth-cover">
                  <PaintingCover
                    onInk={(next) =>
                      setInks((now) =>
                        now.title === next.title && now.knockout === next.knockout ? now : next,
                      )
                    }
                  />
                  {/* Every member's book has the same working title until the Librarian finds theirs. */}
                  <span
                    className="auth-booktitle"
                    style={inks.title ? ({ color: inks.title } as CSSProperties) : undefined}
                  >
                    What Only You Know
                  </span>
                  {author !== undefined && (
                    <span
                      className="auth-author"
                      data-ghost={author ? undefined : true}
                      data-knockout={inks.knockout || undefined}
                    >
                      {author || "Your name"}
                    </span>
                  )}
                </span>
              </span>
            </div>
            <span className="auth-shelf" aria-hidden="true" />
          </section>
        )}
        <main className="auth-r">
          <span className="caption">{caption}</span>
          <h1 className="auth-title">{title}</h1>
          {children}
        </main>
      </div>
    </div>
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
      <label htmlFor={id}>Code</label>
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
              {value[index] ?? ""}
            </span>
          ))}
        </span>
      </span>
    </div>
  );
}
