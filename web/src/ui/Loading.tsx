import {
  createContext,
  type ReactNode,
  useCallback,
  useContext,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react";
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
// MIN_SHOWN_MS, so it never flashes; then it fades out as the page fades in whole.

const SLOW_MS = 200;
const GIVE_UP_MS = 10_000;
const FONTS_MS = 1_000;
const MIN_SHOWN_MS = 600;
const LEAVE_MS = 120;
// Curious at 6s into the wait: the Librarian itself appears at SLOW_MS.
const CURIOUS_MS = 6_000 - SLOW_MS;

const Register = createContext<() => () => void>(() => () => undefined);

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
      setShown(false);
      timers.push(
        setTimeout(() => {
          if (!live) return;
          slowSince.current = Date.now();
          setSlow(true);
          setLeaving(false);
        }, SLOW_MS),
      );
      timers.push(setTimeout(() => live && reveal(), GIVE_UP_MS));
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
      <div
        className="loading-root"
        data-hidden={shown ? undefined : "true"}
        data-settled={settled ? "true" : undefined}
        data-arriving={leaving || undefined}
      >
        {children}
      </div>
      {((slow && !shown) || leaving) && <LoadingScreen page={settled} leaving={leaving} />}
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
