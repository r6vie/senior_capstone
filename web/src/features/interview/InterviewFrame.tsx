import {
  type CSSProperties,
  createContext,
  type ReactNode,
  type RefObject,
  useContext,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react";
import { Link, NavLink } from "react-router-dom";
import { Button } from "../../ui/Button";
import { useAuth } from "../auth/AuthProvider";
import { finishingLater, markFinishLater } from "../auth/joinReturn";
import type { Phase } from "./interviewClient";
import { LeftoverWords } from "./LeftoverWords";
import { reducedMotion } from "./librarian/pen";
import "./InterviewPage.css";
import "../../ui/AppShell.css";
import { CoverTitle } from "../../ui/CoverTitle";
import { Floor } from "../../ui/Floor";
import { Wordmark } from "../../ui/Wordmark";

// The Librarian's line and its top bar, shared by every interview screen: the first interview, adding to
// a book, proposed changes and the reading question.

const PHASES: { id: Phase; label: string }[] = [
  { id: "sweep", label: "First look" },
  { id: "dig", label: "Deeper" },
  { id: "shape", label: "Check" },
];

/** Arriving on a screen starts the keyboard at the Librarian's words. */
export function focusLine() {
  document.querySelector<HTMLElement>(".iv-say")?.focus({ preventScroll: true });
}

// A wait this long gets one calm line.
const SLOW_AFTER_MS = 10_000;
/** A wait shorter than this shows nothing new: what was there stays, so a quick reply never flashes a line. */
export const WAIT_SHOWS_AFTER_MS = 300;

/** A line that starts with "The Librarian" needs no label saying who speaks. Today every such line is a
 * wait; this keeps the rule for any that isn't. */
function namesLibrarian(say: ReactNode): boolean {
  return typeof say === "string" && say.startsWith("The Librarian");
}

export function Frame({
  phase,
  say,
  busy,
  canLeave = true,
  quiet = false,
  eyebrow,
  slowAfter = SLOW_AFTER_MS,
  stillLine = "Still working. Your answers are saved.",
  line = true,
  plainTop = false,
  appTop = false,
  children,
}: {
  /** The app's own top bar, the wordmark and the avatar and nothing else: the review, the way out before shelving. */
  appTop?: boolean;
  /** The question screens' top bar (IvTop) in place of this one, for a wait that ends on a question, so the bar
   *  doesn't change when the question lands. */
  plainTop?: boolean;
  /** False where the page carries the Librarian's line itself (the book reveal), so the top has only the bar. */
  line?: boolean;
  /** How long a wait runs before it says it's still working. */
  slowAfter?: number;
  /** What it says then; shorter where the page already says the answers are saved. */
  stillLine?: string;
  phase?: Phase;
  canLeave?: boolean;
  /** The line steps back, on a screen where something below it is the focus. */
  quiet?: boolean;
  /** A small caption above the Librarian's words. */
  eyebrow?: string;
  say: ReactNode;
  /** While the Librarian works, the member's side holds still rather than greying out. */
  busy?: boolean;
  children?: ReactNode;
}) {
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    setSlow(false);
    if (!busy) return;
    const timer = setTimeout(() => setSlow(true), slowAfter);
    return () => clearTimeout(timer);
  }, [busy, slowAfter]);
  // The label steps aside with the line: only once the waiting line shows (Waiting), never for a quick reply.
  const [waitShows, setWaitShows] = useState(false);
  useEffect(() => {
    setWaitShows(false);
    if (!busy) return;
    const timer = setTimeout(() => setWaitShows(true), WAIT_SHOWS_AFTER_MS);
    return () => clearTimeout(timer);
  }, [busy]);

  return (
    <div className="interview">
      {appTop ? (
        <AppTop />
      ) : plainTop ? (
        <IvTop links={canLeave ? "shown" : "off"} />
      ) : (
        <header className="iv-top">
          <Wordmark />
          {phase && (
            <ol className="iv-phases" aria-label="Where we are">
              {PHASES.map((item) => (
                <li key={item.id} aria-current={item.id === phase ? "step" : undefined}>
                  {item.label}
                </li>
              ))}
            </ol>
          )}
          {canLeave && (
            <Link to="/my-book" className="button button-quiet">
              Leave for now
            </Link>
          )}
        </header>
      )}
      {/* No band (StartReveal): the Librarian's line runs across the top of the page, under a small label
          unless the line already names it. On a wait the label is hidden but keeps its place, so the line
          doesn't move when the wait starts or ends. */}
      {line && (
        <section className="iv-line">
          {(eyebrow || !namesLibrarian(say)) && (
            <span
              className="iv-eyebrow"
              data-hidden={waitShows || undefined}
              aria-hidden={waitShows || undefined}
            >
              {eyebrow ?? "The Librarian"}
            </span>
          )}
          <h1 className="iv-say" data-quiet={quiet || undefined} tabIndex={-1} aria-live="polite">
            {say}
          </h1>
          {slow && (
            <p className="iv-still" role="status">
              {stillLine}
            </p>
          )}
        </section>
      )}
      {/* Outside the part that goes inert during a wait: these words have to stay selectable. */}
      <LeftoverWords />
      <main className="iv-act" tabIndex={-1} inert={busy} aria-busy={busy}>
        {children}
      </main>
    </div>
  );
}

/** The plain top bar of the question screens and the intro book: the wordmark, Leave for now, the avatar. */
/** The links' state: shown; fading with the question as the interview ends (400ms); or off, through the end and the
 *  reveal (UI Design, 2026-12-08). Faded or off, they keep their place, so the wordmark never moves. */
type TopLinks = "shown" | "fading" | "off";

export function IvTop({ links = "shown" }: { links?: TopLinks }) {
  const { user } = useAuth();
  // Someone who came from Join can finish later, back on the shelf (open browsing, Josef 2026-12-06).
  const later = finishingLater();
  const gone = links !== "shown";
  return (
    <header className="iv-top iv-top-plain">
      <Wordmark />
      <span className="iv-grow" />
      <span className="iv-top-links" data-links={links} inert={gone} aria-hidden={gone || undefined}>
        {later ? (
          <Link to="/" className="button button-quiet" onClick={() => markFinishLater(false)}>
            Finish later
          </Link>
        ) : (
          <Link to="/my-book" className="button button-quiet">
            {/* Whole words in each, so the button's underline runs unbroken. */}
            <span className="iv-wide-only">Leave for now</span>
            <span className="iv-narrow-only">Leave</span>
          </Link>
        )}
        {user && (
          <Link to="/my-book" className="avatar" aria-label="My book">
            {user.first_name.charAt(0)}
            {user.last_name?.charAt(0)}
          </Link>
        )}
      </span>
    </header>
  );
}

/** The app's top bar as every other page has it (AppShell), with only the wordmark and the avatar. */
function AppTop() {
  const { user } = useAuth();
  return (
    <header className="top-bar">
      <Wordmark />
      {user && (
        <div className="top-bar-end">
          <NavLink to="/my-book" className="avatar" aria-label="My book">
            {user.first_name.charAt(0)}
          </NavLink>
        </div>
      )}
    </header>
  );
}

/** The question screen (InterviewA): a plain header, the spectacles and the question number, the question as
 * words on the page, and the answer card under it. */
export function AskFrame({
  eyebrow,
  question,
  typing = false,
  busy,
  mark,
  sent = false,
  finishing = false,
  leaving = false,
  floor,
  aside,
  children,
}: {
  /** "Question 3", or "Adding to your book" in a round on a shelved book. */
  eyebrow: string;
  question: ReactNode;
  /** The question is typing in: its place keeps its final size, and the box waits empty until it's whole. */
  typing?: boolean;
  busy?: boolean;
  /** The Librarian's spectacles, at the head of the question. */
  mark?: ReactNode;
  /** An answer was sent: the words go a shade lighter while the Librarian reads them. */
  sent?: boolean;
  /** Ending an adding round: Send goes quiet and Speak and Skip step away, in place of the foot's dots. */
  finishing?: boolean;
  /** The interview is ending: the question and the box sink and fade, and the floor stays. */
  leaving?: boolean;
  /** The floor's colour, where it isn't ink (the Librarian away: dusk blue). */
  floor?: string;
  /** What stands on the floor in the answer's place (the dozing Librarian), outside the question's column. */
  aside?: ReactNode;
  children?: ReactNode;
}) {
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    setSlow(false);
    if (!busy) return;
    const timer = setTimeout(() => setSlow(true), SLOW_AFTER_MS);
    return () => clearTimeout(timer);
  }, [busy]);
  const keys = useKeyboardUp();
  const frame = useRef<HTMLDivElement>(null);
  useAnswerRoom(frame);

  return (
    <div ref={frame} className="interview iv-ask" data-keys={keys || undefined}>
      <IvTop links={leaving ? "fading" : "shown"} />
      <Floor halo={floor} />
      {aside}
      {/* Outside the part that goes inert during a wait: these words have to stay selectable. */}
      <LeftoverWords />
      <main
        className="iv-act"
        tabIndex={-1}
        inert={busy}
        aria-busy={busy}
        data-typing={typing || undefined}
        data-sent={sent || undefined}
        data-finishing={finishing || undefined}
        data-leaving={leaving || undefined}
      >
        <div className="iv-question">
          <div className="iv-qhead">
            {mark && <span className="iv-qmark">{mark}</span>}
            <p className="iv-qeye">{eyebrow}</p>
          </div>
          <h1 className="iv-say iv-q" data-typing={typing || undefined} tabIndex={-1} aria-live="polite">
            {question}
          </h1>
          {slow && (
            <p className="iv-still" role="status">
              Still working. Your answers are saved.
            </p>
          )}
        </div>
        <div className="lib-main">{children}</div>
      </main>
    </div>
  );
}

/** On a window, the answer box is its full 300px where the screen has room and gives way (to 140) where it hasn't, so
 * the foot with Send stays on the first screen of a short window: the room left under the question, measured again
 * whenever the window or anything above the box changes size. (A phone packs the screen in CSS: Librarian.css.) */
function useAnswerRoom(frame: RefObject<HTMLDivElement | null>) {
  useLayoutEffect(() => {
    const element = frame.current;
    if (!element) return;
    const look = () => {
      const field = element.querySelector<HTMLElement>(".lib-field");
      if (!field) return;
      // Layout offsets, not the drawn box: the arrival moves the card with a transform that mustn't be counted.
      let top = 0;
      for (let at: HTMLElement | null = field; at; at = at.offsetParent as HTMLElement | null)
        top += at.offsetTop;
      const foot = element.querySelector<HTMLElement>(".lib-afoot")?.offsetHeight ?? 0;
      // The visual viewport: on a phone with the keyboard up, the room is what the keys leave.
      const high = window.visualViewport?.height ?? window.innerHeight;
      const room = Math.floor(high - top - foot - 24);
      if (element.style.getPropertyValue("--iv-room") === `${room}px`) return;
      element.style.setProperty("--iv-room", `${room}px`);
      // The answer box caps its height at this room (useCappedBox).
      window.dispatchEvent(new Event("iv-room"));
    };
    look();
    window.addEventListener("resize", look);
    window.visualViewport?.addEventListener("resize", look);
    // The question changing length, the box arriving after the typing, a message over the foot.
    const watch = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(look);
    const act = element.querySelector(".iv-act");
    if (act) watch?.observe(act);
    return () => {
      window.removeEventListener("resize", look);
      window.visualViewport?.removeEventListener("resize", look);
      watch?.disconnect();
    };
  }, [frame]);
}

/** On a phone with the keyboard up, the screen packs above the keys (InterviewA): the visual viewport is what's left. */
function useKeyboardUp(): boolean {
  const [up, setUp] = useState(false);
  useEffect(() => {
    const view = window.visualViewport;
    if (!view) return;
    const look = () => {
      const narrow = window.matchMedia?.("(max-width: 719px)").matches;
      const shut = window.innerHeight - view.height;
      setUp(Boolean(narrow) && shut > 150);
      document.documentElement.style.setProperty("--iv-view-h", `${view.height}px`);
    };
    look();
    view.addEventListener("resize", look);
    return () => {
      view.removeEventListener("resize", look);
      document.documentElement.style.removeProperty("--iv-view-h");
    };
  }, []);
  return up;
}

// One letter every this many milliseconds: about 40 characters a second, readable as typing (InterviewA).
const TYPE_MS = 25;

/** The first question typing in at the top (StartOpen), letter by letter, once `after` milliseconds
 * have passed. */
export function TypedQuestion({ text, after, onDone }: { text: string; after: number; onDone: () => void }) {
  // With reduced motion the question is simply there, whole.
  const [still] = useState(reducedMotion);
  const [count, setCount] = useState(still ? text.length : 0);
  const done = useRef(onDone);
  done.current = onDone;
  useEffect(() => {
    if (still) return;
    let timer: ReturnType<typeof setTimeout>;
    let typed = 0;
    const tick = () => {
      typed += 1;
      setCount(typed);
      if (typed < text.length) timer = setTimeout(tick, TYPE_MS);
      else done.current();
    };
    timer = setTimeout(tick, after);
    return () => clearTimeout(timer);
  }, [text, after, still]);
  const box = useRef<HTMLSpanElement>(null);
  const now = useRef<HTMLSpanElement>(null);
  const [caret, setCaret] = useState<CSSProperties | null>(null);
  // The typed layer is the whole question, one run of text laid out exactly as it ends; the letters not yet typed are
  // only painted out. Splitting it (typed letters, a caret in the line, the rest) let a line break at the caret and
  // wrap the paragraph differently: a half-typed word waited at a line's end and then dropped (Josef, 2026-12-10).
  useLayoutEffect(() => {
    const words = now.current?.firstChild;
    const unseen = untyped();
    if (!words || !unseen || count >= text.length) {
      setCaret(null);
      return;
    }
    const rest = document.createRange();
    rest.setStart(words, count);
    rest.setEnd(words, text.length);
    unseen.add(rest);
    // The caret stands after the last typed letter, drawn over the words, never among them.
    const letter = document.createRange();
    letter.setStart(words, Math.max(0, count - 1));
    letter.setEnd(words, Math.max(1, count));
    const lines = letter.getClientRects?.();
    const at = lines?.[lines.length - 1];
    const origin = box.current?.getBoundingClientRect();
    setCaret(
      at && origin
        ? ({
            left: (count ? at.right : at.left) - origin.left,
            "--line-top": `${at.top - origin.top}px`,
            "--line-height": `${at.height}px`,
          } as CSSProperties)
        : null,
    );
    return () => {
      unseen.delete(rest);
    };
  }, [count, text]);
  // The whole question is there from the first letter, so its place is its final size and nothing under it moves as it
  // wraps. Screen readers read that whole question, once.
  return (
    <span className="iv-typed" ref={box}>
      <span className="iv-typed-now" ref={now}>
        {text}
      </span>
      {caret && <span className="iv-caret" aria-hidden="true" style={caret} />}
    </span>
  );
}

/** The letters of a question not yet typed, painted out (`::highlight(typing-rest)` in Librarian.css), or null where
 *  the browser can't: there the question is simply whole. */
let unseenLetters: Highlight | null = null;
function untyped(): Highlight | null {
  if (unseenLetters) return unseenLetters;
  if (typeof Highlight === "undefined" || typeof CSS === "undefined" || !CSS.highlights) return null;
  unseenLetters = new Highlight();
  CSS.highlights.set("typing-rest", unseenLetters);
  return unseenLetters;
}

export function Waiting({ children, holding }: { children: ReactNode; holding?: ReactNode }) {
  // For a moment the line stays as it was; a reply that quick never shows a waiting line at all.
  const [shown, setShown] = useState(!holding);
  useEffect(() => {
    if (shown) return;
    const timer = setTimeout(() => setShown(true), WAIT_SHOWS_AFTER_MS);
    return () => clearTimeout(timer);
  }, [shown]);
  if (!shown) return <>{holding}</>;
  // The line keeps the height of what it held, so the page doesn't jump while the Librarian thinks.
  return (
    <>
      {holding && (
        <span className="iv-holding" aria-hidden="true">
          {holding}
        </span>
      )}
      <span className="iv-waiting" data-over={Boolean(holding)}>
        {children}
      </span>
    </>
  );
}

// Set when the last call failed in a way that is safe to repeat (the Librarian couldn't answer).
export const RetryContext = createContext<(() => void) | null>(null);

export function ErrorMessage({ message }: { message: string | null }) {
  const retry = useContext(RetryContext);
  const box = useRef<HTMLDivElement>(null);
  // On a phone the member can be several chapters away from where the error appears.
  useEffect(() => {
    if (message) box.current?.scrollIntoView?.({ block: "nearest" });
  }, [message]);
  if (!message) return null;
  return (
    <div className="iv-error" ref={box}>
      <div className="message message-error" role="alert">
        <span>{message}</span>
      </div>
      {retry && (
        <Button variant="secondary" className="iv-sm" onClick={retry}>
          Try again
        </Button>
      )}
    </div>
  );
}

export function SmallBook({ title, author }: { title: string; author: string }) {
  return (
    // The title and name are printed beside it, so a screen reader shouldn't hear them twice.
    <span className="book book-sm" aria-hidden="true">
      <span className="book-cover">
        <CoverTitle title={title} />
        <span className="book-author">{author}</span>
      </span>
    </span>
  );
}
