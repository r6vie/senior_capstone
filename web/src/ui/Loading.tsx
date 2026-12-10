import {
  createContext,
  type ReactNode,
  Suspense,
  useCallback,
  useContext,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react";
import {
  type Location,
  UNSAFE_LocationContext,
  useLocation,
  useNavigationType,
  useOutlet,
} from "react-router-dom";
import "./Loading.css";
import { LibrarianRig } from "./rig";

// Pages appear whole, not piece by piece (docs/design/system.md, Additions, "Loading").
//
// A page that is still fetching what it needs renders <PageLoading /> in place of its content. While any
// <PageLoading /> is mounted, the screen stays hidden; once none is, it waits for the fonts (the first time
// only) and shows everything at once. If that takes longer than SLOW_MS, a quiet still placeholder shows in the
// meantime, so a fast page never flashes one. After GIVE_UP_MS the screen shows anyway, so nothing can hide it
// for good. The top bar waits with the first page, then stays up while later pages load under it.
//
// The slow wait is the Librarian fetching (system.md, "Build handoff: loading"). Once it shows it stays at least
// MIN_SHOWN_MS, so it never flashes; then it fades out in place as the page fades in whole.
//
// Moving to another page under the header (HeldOutlet), the page you're on stays up, live, while the next one
// loads its code and what it first needs out of sight; it swaps in whole the moment it's ready. Only a wait past
// SLOW_MS hands over to the Librarian (Josef, 2026-12-08: loading fits the real waits).

const SLOW_MS = 1_000;
const GIVE_UP_MS = 10_000;
const FONTS_MS = 1_000;
const MIN_SHOWN_MS = 600;
const LEAVE_MS = 120;
// Curious at 6s into the wait: the Librarian itself appears at SLOW_MS.
const CURIOUS_MS = 6_000 - SLOW_MS;

const Register = createContext<() => () => void>(() => () => undefined);
/** Tells the gate a page has already been waited for this long out of sight, so the Librarian comes on time. */
const Waited = createContext<(ms: number) => void>(() => undefined);

/** Most a first screen's pictures are waited for before `afterFirstScreen` lets other work start anyway. */
const PICTURES_MS = 4_000;

let firstScreenShown: () => void = () => undefined;
const firstScreen = new Promise<void>((shown) => {
  firstScreenShown = shown;
});
const firstScreenWhole = firstScreen
  .then(() => new Promise((painted) => requestAnimationFrame(painted)))
  .then(() => {
    const arriving = [...document.images].filter((image) => !image.complete);
    const arrived = arriving.map(
      (image) =>
        new Promise((done) => {
          image.addEventListener("load", done, { once: true });
          image.addEventListener("error", done, { once: true });
        }),
    );
    return Promise.race([Promise.all(arrived), new Promise((done) => setTimeout(done, PICTURES_MS))]);
  })
  .then(() => undefined);

/** Settles once the first screen is up and its pictures have arrived (or after PICTURES_MS): the time for work that
 *  screen doesn't need, such as fetching other pages' code, so on a slow connection it doesn't share the line with
 *  what the member is waiting to see. */
export function afterFirstScreen(): Promise<void> {
  return firstScreenWhole;
}

let fontsSettled = false;
async function fontsReady(): Promise<void> {
  if (fontsSettled || typeof document === "undefined" || !document.fonts) return;
  await Promise.race([document.fonts.ready, new Promise((done) => setTimeout(done, FONTS_MS))]);
  fontsSettled = true;
}

export function LoadingGate({ children }: { children: ReactNode }) {
  const [pending, setPending] = useState(0);
  const [shown, setShown] = useState(false);
  const [slow, setSlow] = useState(false);
  // The Librarian fading out after a slow wait, while the page fades in.
  const [leaving, setLeaving] = useState(false);
  // After the first screen, the top bar stays up while later pages load under it.
  const [settled, setSettled] = useState(false);
  const slowSince = useRef<number | null>(null);
  const waited = useRef(0);
  const setWaited = useCallback((ms: number) => {
    waited.current = ms;
  }, []);

  const register = useCallback(() => {
    setPending((count) => count + 1);
    return () => setPending((count) => count - 1);
  }, []);

  useEffect(() => {
    let live = true;
    const timers: ReturnType<typeof setTimeout>[] = [];
    const reveal = () => {
      const wasSlow = slowSince.current !== null;
      slowSince.current = null;
      setShown(true);
      setSlow(false);
      setSettled(true);
      firstScreenShown();
      if (wasSlow) {
        setLeaving(true);
        timers.push(setTimeout(() => live && setLeaving(false), LEAVE_MS));
      }
    };
    if (pending > 0) {
      const already = waited.current;
      waited.current = 0;
      setShown(false);
      timers.push(
        setTimeout(
          () => {
            if (!live) return;
            slowSince.current = Date.now();
            setSlow(true);
            setLeaving(false);
          },
          Math.max(0, SLOW_MS - already),
        ),
      );
      timers.push(setTimeout(() => live && reveal(), Math.max(0, GIVE_UP_MS - already)));
    } else {
      fontsReady().then(() => {
        if (!live) return;
        const since = slowSince.current;
        const wait = since === null ? 0 : Math.max(0, MIN_SHOWN_MS - (Date.now() - since));
        if (wait === 0) reveal();
        else timers.push(setTimeout(() => live && reveal(), wait));
      });
    }
    return () => {
      live = false;
      for (const timer of timers) clearTimeout(timer);
    };
  }, [pending]);

  return (
    <Register.Provider value={register}>
      <Waited.Provider value={setWaited}>
        <div
          className="loading-root"
          data-hidden={shown ? undefined : "true"}
          data-settled={settled ? "true" : undefined}
          data-arriving={leaving || undefined}
        >
          {children}
        </div>
        {((slow && !shown) || leaving) && <LoadingScreen page={settled} leaving={leaving} />}
      </Waited.Provider>
    </Register.Provider>
  );
}

/** Rendered by a page while it fetches what it needs to show: keeps the screen hidden until it's ready. */
export function PageLoading() {
  const register = useContext(Register);
  // Before paint, so the page's empty frame never shows for even one frame.
  useLayoutEffect(() => register(), [register]);
  return null;
}

/** Which page an address shows: one page's addresses (the shelf and a book open over it, one checkout and another)
 *  share it, so moving between them stays in the page, which handles that itself. */
function pageOf(pathname: string): string {
  if (pathname === "/" || pathname.startsWith("/books/")) return "/";
  return pathname
    .split("/")
    .map((part) => (/\d/.test(part) && part.length >= 8 ? ":id" : part))
    .join("/");
}

/** A page in the outlet: its address, which page that is, and (once it's no longer the address) what it showed. */
type Held = { location: Location; key: string; element?: ReactNode };
/** The page that just gave up the screen, fading out over the next where it stood (`box`, in the window). */
type Leaving = Held & { box: { top: number; left: number; width: number } };

/** The dissolve between two pages: the same as search's (LibrarianSearch.css). */
const DISSOLVE_MS = 220;

/** The routed page under the header. Moving to another page, the one on screen stays (with its own address) while
 *  the next renders out of sight, fetching its code and what it first shows; it takes the screen once it renders
 *  no <PageLoading />. A wait past SLOW_MS swaps it in under the Librarian instead. `onShown` hears which address
 *  is on screen, for what follows it (scrolling to the top, focusing the heading). */
export function HeldOutlet({ onShown }: { onShown?: (location: Location) => void }) {
  const outlet = useOutlet();
  const location = useLocation();
  const navigationType = useNavigationType();
  const gateRegister = useContext(Register);
  const tellWaited = useContext(Waited);
  const key = pageOf(location.pathname);
  // What the outlet showed at the last commit: the page on screen's, until the address changes.
  const lastOutlet = useRef(outlet);
  const [state, setState] = useState<{
    at: string;
    shown: Held;
    incoming: Held | null;
    leaving: Leaving | null;
  }>(() => ({ at: location.key, shown: { location, key }, incoming: null, leaving: null }));
  let { shown, incoming, leaving } = state;
  if (state.at !== location.key) {
    // A new address: the same page just takes it; another loads out of sight while this one stays.
    const next = { location, key };
    if (key === shown.key) {
      shown = next;
      incoming = null;
    } else {
      if (shown.element === undefined) shown = { ...shown, element: lastOutlet.current };
      incoming = next;
    }
    // Back to the page still fading out: it is drawn afresh instead.
    if (leaving && leaving.key === key) leaving = null;
    setState({ at: location.key, shown, incoming, leaving });
  }
  useLayoutEffect(() => {
    lastOutlet.current = outlet;
  });

  // The incoming page's waits, counted apart from the gate's.
  const pending = useRef(0);
  const incomingBox = useRef<HTMLDivElement>(null);
  const shownBox = useRef<HTMLDivElement>(null);
  const swap = useCallback((anyway = false) => {
    // A page that has drawn nothing (a redirect on its way) never takes the screen from one that has.
    if (!anyway && !incomingBox.current?.childElementCount) return;
    // The page going stays where it stands and fades out over the one coming (Josef, 2026-12-08: no flash between
    // pages); with reduced motion, or after a slow wait (the Librarian takes the screen), it is a plain cut.
    const stood = shownBox.current?.getBoundingClientRect();
    const still = typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
    setState((now) => {
      if (!now.incoming) return now;
      const box =
        stood && !still && !anyway ? { top: stood.top, left: stood.left, width: stood.width } : null;
      return {
        ...now,
        shown: now.incoming,
        incoming: null,
        leaving: box && now.shown.element !== undefined ? { ...now.shown, box } : null,
      };
    });
  }, []);

  // The page going is cut off at the top of the page's space (the header's foot, once the new page has scrolled),
  // so it never draws over the header; it is gone once faded.
  const leavingBox = useRef<HTMLDivElement>(null);
  const leavingKey = leaving?.location.key;
  useLayoutEffect(() => {
    if (!leavingKey) return;
    const clip = () => {
      const element = leavingBox.current;
      const room = element?.parentElement?.getBoundingClientRect();
      if (!element || !room) return;
      const top = Number.parseFloat(element.style.top) || 0;
      element.style.clipPath = `inset(${Math.max(0, room.top - top)}px 0 0 0)`;
    };
    clip();
    // Again once the page coming has taken its scroll (AppShell, in this same commit): still before the paint.
    const frame = requestAnimationFrame(clip);
    const timer = setTimeout(
      () => setState((now) => (now.leaving?.location.key === leavingKey ? { ...now, leaving: null } : now)),
      DISSOLVE_MS,
    );
    return () => {
      cancelAnimationFrame(frame);
      clearTimeout(timer);
    };
  }, [leavingKey]);
  const incomingRegister = useCallback(() => {
    pending.current += 1;
    let done = false;
    return () => {
      if (done) return;
      done = true;
      pending.current -= 1;
      // After the commit: a fallback going and the page's own <PageLoading /> coming are one commit.
      queueMicrotask(() => {
        if (pending.current === 0) swap();
      });
    };
  }, [swap]);
  const waitingFor = incoming?.location.key;
  useLayoutEffect(() => {
    if (!waitingFor) return;
    // Its children registered their waits before this runs: none means it's ready now, before paint.
    if (pending.current === 0) {
      swap();
      return;
    }
    const started = Date.now();
    const timer = setTimeout(() => {
      tellWaited(Date.now() - started);
      swap(true);
    }, SLOW_MS);
    return () => clearTimeout(timer);
  }, [waitingFor, swap, tellWaited]);

  // biome-ignore lint/correctness/useExhaustiveDependencies: the address on screen changing is the event
  useLayoutEffect(() => onShown?.(shown.location), [shown.location]);

  const pages: Held[] = [...(leaving ? [leaving] : []), shown, ...(incoming ? [incoming] : [])];
  // One list, keyed by page, so the incoming page keeps its state as it takes the screen, and the page going keeps
  // its own as it fades.
  return pages.map((page) => {
    const waiting = page === incoming;
    const going = page === leaving && leaving ? leaving.box : null;
    const away = waiting || Boolean(going);
    return (
      <div
        key={page.key}
        ref={waiting ? incomingBox : going ? leavingBox : shownBox}
        className="held-page"
        data-incoming={waiting || undefined}
        data-leaving={going ? true : undefined}
        style={going ? { top: going.top, left: going.left, width: going.width } : undefined}
        aria-hidden={away || undefined}
        inert={away || undefined}
      >
        <UNSAFE_LocationContext.Provider value={{ location: page.location, navigationType }}>
          <Register.Provider value={waiting ? incomingRegister : gateRegister}>
            <Suspense fallback={<PageLoading />}>{page.element ?? outlet}</Suspense>
          </Register.Provider>
        </UNSAFE_LocationContext.Provider>
      </div>
    );
  });
}

/** The slow wait: the Librarian fetching, alone on the paper. On the first screen it's large, in the middle of the
 *  screen; under the header (a later page) it's a size down, in the middle of the page's space. A wait past 6s gets
 *  one Curious, then back to fetching. */
function LoadingScreen({ page, leaving }: { page: boolean; leaving: boolean }) {
  const [curious, setCurious] = useState(false);
  useEffect(() => {
    const timer = setTimeout(() => setCurious(true), CURIOUS_MS);
    return () => clearTimeout(timer);
  }, []);
  return (
    <div className="loading-screen" data-page={page || undefined} data-leaving={leaving || undefined}>
      <div role="status" aria-label="Loading" className="loading-fetch">
        <LibrarianRig
          className="loading-glasses"
          expression={curious ? "curious" : "fetch"}
          then={curious ? "fetch" : undefined}
        />
        <span className="loading-shadow" aria-hidden="true" />
      </div>
    </div>
  );
}
