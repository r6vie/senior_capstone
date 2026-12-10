import { type ReactNode, type RefObject, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { Link, NavLink, useLocation, useNavigationType } from "react-router-dom";
import { rememberPagesFor } from "../api/remember";
import { useAuth } from "../features/auth/AuthProvider";
import { setJoinReturn } from "../features/auth/joinReturn";
import { ownBookFor } from "../features/discovery/bookPreload";
import { SearchControl } from "../features/discovery/SearchControl";
import { rememberShelfFor } from "../features/discovery/useShelf";
import { LegalShort } from "../features/legal/LegalLinks";
import "./AppShell.css";
import { ErrorBoundary, PageBroke } from "./ErrorBoundary";
import { OPEN_SEARCH } from "./ErrorPage";
import { HeldOutlet, PageLoading } from "./Loading";
import { useNarrow } from "./useNarrow";
import { usePageFocus } from "./usePageFocus";
import { Wordmark } from "./Wordmark";

// The frame: top bar, navigation and the page's room. Signed out (open browsing, Josef 2026-12-06) the bar holds
// the search field and a white Join only; Sign in lives on the Join page, and the places appear once you're a
// member. Your book, with Settings under it, is reached from the avatar, at every width ("your book and settings,
// one page"). On a phone the other places fold into the ☰ menu, with no tab bar ("Trove on a phone", "A menu at the
// top, no tab bar").
export const NAV_ITEMS = [
  { to: "/", label: "Shelf" },
  { to: "/checkouts", label: "Checkouts" },
];

/** The shelf and a book open over it are one place: moving between them keeps the shelf where it was. */
function onShelf(path: string) {
  return path === "/" || path.startsWith("/books/");
}

/** The frame around the routed page; a page outside the frame's routes (the interview) can pass its own `children`
 *  to stand under the same header (the Librarian away, ErrorPages). */
export function AppShell({ children }: { children?: ReactNode } = {}) {
  const { user, loading, unsure } = useAuth();
  const search = useRef<HTMLInputElement>(null);
  const topBar = useRef<HTMLElement>(null);
  const page = useRef<HTMLDivElement>(null);
  const menuButton = useRef<HTMLButtonElement>(null);
  const [menuOpen, setMenuOpen] = useState(false);
  // A member's search is open: the header stays, its field is the search bar, and the page under it steps away.
  const [searching, setSearching] = useState(false);
  const scrolled = useRef(0);
  const { pathname, key: locationKey } = useLocation();
  const navigationType = useNavigationType();
  // The address whose page is on screen: while the next page loads out of sight (HeldOutlet), the last one stays.
  const [shownAt, setShownAt] = useState({ path: pathname, key: locationKey });
  // The page itself, the same element across the shell's own changes: opening search (or the menu) re-renders the
  // shell, and the page under it, a shelf of books, would be drawn again in the frames the search field glides.
  const outlet = useMemo(
    () => <HeldOutlet onShown={(location) => setShownAt({ path: location.pathname, key: location.key })} />,
    [],
  );
  const shownPath = shownAt.path;
  usePageFocus(page, topBar, children ? pathname : shownPath);

  // A new page starts at its top, not wherever the last one (or the keyboard on the sign-in page) left the
  // window: when it takes the screen, not before, under the old page as it fades (HeldOutlet). Back and forward
  // return to where that page was, and coming home returns to the shelf's place (Josef, 2026-12-08). The app keeps
  // these places itself: the browser's own would scroll the page still on screen while the next one loads.
  const lastPath = useRef<string | null>(null);
  const onScreen = children ? pathname : shownPath;
  const onScreenKey = children ? locationKey : shownAt.key;
  const places = useRef(new Map<string, number>());
  const shelfPlace = useRef(0);
  const placeOf = useRef({ path: onScreen, key: onScreenKey });
  useEffect(() => {
    if ("scrollRestoration" in history) history.scrollRestoration = "manual";
    const note = () => {
      places.current.set(placeOf.current.key, window.scrollY);
      if (onShelf(placeOf.current.path)) shelfPlace.current = window.scrollY;
    };
    window.addEventListener("scroll", note, { passive: true });
    return () => window.removeEventListener("scroll", note);
  }, []);
  useLayoutEffect(() => {
    const before = lastPath.current;
    lastPath.current = onScreen;
    placeOf.current = { path: onScreen, key: onScreenKey };
    if (before === onScreen) return;
    if (before !== null && onShelf(before) && onShelf(onScreen)) return;
    const back = navigationType === "POP" ? places.current.get(onScreenKey) : undefined;
    const home = before !== null && onShelf(onScreen) ? shelfPlace.current : undefined;
    window.scrollTo(0, back ?? home ?? 0);
  }, [onScreen, onScreenKey, navigationType]);

  // Search holds the page where it was, and puts it back there on closing (system.md, "Opening search").
  useLayoutEffect(() => {
    if (!searching) return;
    const root = document.documentElement;
    scrolled.current = window.scrollY;
    const before = root.style.overflow;
    root.style.overflow = "hidden";
    return () => {
      root.style.overflow = before;
      window.scrollTo(0, scrolled.current);
    };
  }, [searching]);
  // Leaving for another place (a link from an open book) ends the search.
  // biome-ignore lint/correctness/useExhaustiveDependencies: the path changing is what ends it
  useEffect(() => setSearching(false), [pathname]);

  // Moving to another place closes the menu.
  // biome-ignore lint/correctness/useExhaustiveDependencies: the path changing is what closes it
  useEffect(() => setMenuOpen(false), [pathname]);
  // The menu is the phone's: a window widened past the phone layout (a rotated tablet, a resized window) has the
  // places in its top bar again, so the menu closes rather than staying over a page it has made inert.
  const narrow = useNarrow();
  useEffect(() => {
    if (!narrow) setMenuOpen(false);
  }, [narrow]);

  // Whose book is "my book" changes with who is signed in. Before paint rather than after: layout effects run before
  // the page's own effects, so this never forgets what the shelf has just started reading (FrontDesk's preload).
  // biome-ignore lint/correctness/useExhaustiveDependencies: the member changing is what calls for a fresh look
  useLayoutEffect(() => {
    ownBookFor(user?.id ?? null);
    rememberShelfFor(user?.id ?? null);
    rememberPagesFor(user?.id ?? null);
  }, [user?.id]);

  // Back from joining through the search panel: straight into search, with the field focused (Josef, 2026-12-06).
  const arrival = useLocation().state as { openSearch?: boolean; query?: string } | null;
  // biome-ignore lint/correctness/useExhaustiveDependencies: once, as the member arrives
  useEffect(() => {
    if (arrival?.openSearch && user) requestAnimationFrame(() => search.current?.focus());
  }, [Boolean(user)]);

  // "Search the shelf" on the error page opens the header's search.
  useEffect(() => {
    const open = () => search.current?.focus({ preventScroll: true });
    window.addEventListener(OPEN_SEARCH, open);
    return () => window.removeEventListener(OPEN_SEARCH, open);
  }, []);

  // "/" goes to the search, as the key hint in the field says, unless the member is already typing.
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "/" || event.metaKey || event.ctrlKey || event.altKey) return;
      const target = event.target as HTMLElement | null;
      if (target?.closest("input, textarea, select, [contenteditable]")) return;
      event.preventDefault();
      search.current?.focus({ preventScroll: true });
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, []);

  return (
    <div className="app-shell" data-searching={searching || undefined}>
      {/* Until the server says whether this is a member, the screen waits whole (ui/Loading.tsx). */}
      {loading && <PageLoading />}
      <header className="top-bar" ref={topBar} data-searching={searching || undefined}>
        <Wordmark
          onClick={(event) => {
            // While searching, the wordmark closes search and puts you back where you were.
            if (!searching) return;
            event.preventDefault();
            setSearching(false);
          }}
        />
        {user && (
          <nav className="nav" aria-label="Main">
            {NAV_ITEMS.map((item) => (
              <NavLink key={item.to} to={item.to} end={item.to === "/"}>
                {item.label}
              </NavLink>
            ))}
          </nav>
        )}
        {/* Unsure whether this is a member (the account check failed, not a 401): the wordmark alone, so a member
            is never offered Join, until the quiet re-check answers (AuthProvider). */}
        {!unsure && (
          <div className="top-bar-end">
            <SearchControl
              triggerRef={search}
              visitor={!user}
              startQuery={arrival?.openSearch && user ? arrival.query : undefined}
              open={searching}
              onOpenChange={setSearching}
            />
            {user ? (
              <>
                <NavLink to="/my-book" className="avatar" aria-label="My book">
                  {user.first_name.charAt(0)}
                </NavLink>
                <button
                  ref={menuButton}
                  type="button"
                  className="menu-button"
                  aria-label="Menu"
                  aria-expanded={menuOpen}
                  aria-controls="phone-menu"
                  onClick={() => setMenuOpen(true)}
                >
                  <MenuGlyph />
                </button>
              </>
            ) : (
              <Link
                to="/sign-up"
                className="button button-secondary top-join"
                onClick={() => setJoinReturn(null)}
              >
                Join
              </Link>
            )}
          </div>
        )}
      </header>
      {menuOpen && user && (
        <PhoneMenu search={search} returnTo={menuButton} onClose={() => setMenuOpen(false)} />
      )}
      <div ref={page} className="shell-room" inert={menuOpen || searching || undefined}>
        <ErrorBoundary resetKey={pathname} fallback={PageBroke}>
          {children ?? outlet}
        </ErrorBoundary>
      </div>
    </div>
  );
}

function MenuGlyph({ close }: { close?: boolean }) {
  return (
    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true">
      {close ? <path d="M5 5l14 14M19 5L5 19" /> : <path d="M3 6h18M3 12h18M3 18h18" />}
    </svg>
  );
}

/** The phone's ☰ menu: a panel dropping from the top over the scrim, with its own copy of the top bar (☰ turned to
 *  ×), so it reads the same wherever the page is scrolled. The page behind is inert while it is open. */
function PhoneMenu({
  search,
  returnTo,
  onClose,
}: {
  search: RefObject<HTMLInputElement | null>;
  returnTo: RefObject<HTMLButtonElement | null>;
  onClose: () => void;
}) {
  const { signOut } = useAuth();
  const panel = useRef<HTMLDivElement>(null);
  const restore = useRef(true);

  useEffect(() => {
    const root = document.documentElement;
    const before = root.style.overflow;
    root.style.overflow = "hidden";
    panel.current?.querySelector<HTMLElement>("[aria-current='page'], nav a")?.focus({ preventScroll: true });
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    document.addEventListener("keydown", onKey);
    const focusBack = returnTo.current;
    return () => {
      root.style.overflow = before;
      document.removeEventListener("keydown", onKey);
      if (restore.current) focusBack?.focus({ preventScroll: true });
    };
  }, [onClose, returnTo]);

  return (
    <div className="phone-menu" id="phone-menu">
      <button
        type="button"
        className="phone-menu-shade scrim"
        tabIndex={-1}
        aria-hidden="true"
        onClick={onClose}
      />
      <div className="phone-menu-panel" ref={panel} role="dialog" aria-modal="true" aria-label="Menu">
        <div className="phone-menu-bar">
          <Wordmark />
          <button
            type="button"
            className="menu-button menu-search"
            aria-label="Search stories, topics, and people"
            onClick={() => {
              restore.current = false;
              onClose();
              // The search opens from its field, as it does from the top bar.
              requestAnimationFrame(() => search.current?.focus({ preventScroll: true }));
            }}
          >
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <circle cx="11" cy="11" r="7" />
              <path d="m20 20-3.5-3.5" />
            </svg>
          </button>
          <button type="button" className="menu-button" aria-label="Close the menu" onClick={onClose}>
            <MenuGlyph close />
          </button>
        </div>
        <div className="phone-menu-drop">
          <nav className="phone-menu-places" aria-label="Main">
            {NAV_ITEMS.map((item) => (
              <NavLink key={item.to} to={item.to} end={item.to === "/"} onClick={onClose}>
                {item.label}
              </NavLink>
            ))}
          </nav>
          <div className="phone-menu-member">
            <Link to="/my-book#settings" onClick={onClose}>
              Settings
            </Link>
            <button
              type="button"
              onClick={() => {
                restore.current = false;
                void signOut();
              }}
            >
              Sign out
            </button>
          </div>
          <LegalShort className="phone-menu-legal" />
        </div>
      </div>
    </div>
  );
}
