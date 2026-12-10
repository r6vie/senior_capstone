import { type ComponentType, lazy, Suspense, useEffect, useRef, useState } from "react";
import { BrowserRouter, matchPath, Navigate, Outlet, Route, Routes } from "react-router-dom";
import { AuthPage } from "../features/auth/AuthPage";
import { AuthProvider, useAuth } from "../features/auth/AuthProvider";
import { RequireAuth, SignedOutOnly } from "../features/auth/RequireAuth";
import { ResetPasswordPage } from "../features/auth/ResetPasswordPage";
import { VerifyPage } from "../features/auth/VerifyPage";
import { SparkPreviewPage } from "../features/book/SparkPreviewPage";
import { AppShell } from "../ui/AppShell";
import { ErrorPage } from "../ui/ErrorPage";
import { afterFirstScreen, LoadingGate, PageLoading } from "../ui/Loading";

// Pages load their code when first opened, so the first screen downloads only what it needs; the rest
// are fetched quietly once it's up (with its pictures), so moving between pages doesn't wait on a download.
// A link that's pointed at, focused or pressed fetches its page's code at once, ahead of the quiet fetch, so the
// page it opens doesn't wait on it.
// A member's tabs also read their data ahead (`warm`, the name of the page module's preload), so they open at once.
const loaders: (() => Promise<unknown>)[] = [];
const byPath: [string, () => Promise<unknown>][] = [];
const warmers: [string, () => Promise<unknown>][] = [];
function page<K extends string, M extends { [key in K]: ComponentType }>(
  load: () => Promise<M>,
  name: K,
  paths: string[],
  warm?: (module: M) => void,
) {
  // The page once its code is here. React.lazy suspends a page's first draw even then, and React holds what comes
  // back from a suspension for 300ms: every tab's first opening waited that long for nothing.
  let ready: ComponentType | null = null;
  const fetchPage = () =>
    load().then((module) => {
      ready = module[name];
      return module;
    });
  const Lazy = lazy(() => fetchPage().then((module) => ({ default: module[name] as ComponentType })));
  loaders.push(fetchPage);
  for (const path of paths) byPath.push([path, fetchPage]);
  if (warm) for (const path of paths) warmers.push([path, () => load().then(warm)]);
  // biome-ignore lint/correctness/noComponentHookFactories: called only at module level, once for each page
  return function Page() {
    // Chosen once, so the page is never remounted under itself.
    const [Component] = useState<ComponentType>(() => ready ?? Lazy);
    return <Component />;
  };
}
const MyBookPage = page(
  () => import("../features/book/MyBookPage"),
  "MyBookPage",
  ["/my-book"],
  (module) => module.preloadMyBook(),
);
const CheckOutPage = page(() => import("../features/checkouts/CheckOutPage"), "CheckOutPage", [
  "/checkouts/new/:bookId",
]);
const CheckoutsPage = page(
  () => import("../features/checkouts/CheckoutsPage"),
  "CheckoutsPage",
  ["/checkouts"],
  (module) => module.preloadCheckouts(),
);
const CheckoutRoom = page(() => import("../features/checkouts/CheckoutRoom"), "CheckoutRoom", [
  "/checkouts/:checkoutId",
]);
const PastMeetsAll = page(() => import("../features/checkouts/PastMeetsPage"), "PastMeetsAll", [
  "/checkouts/past-meets",
]);
const PastMeetsPage = page(() => import("../features/checkouts/PastMeetsPage"), "PastMeetsPage", [
  "/past-meets",
]);
const ShelfPage = page(() => import("../features/discovery/ShelfPage"), "ShelfPage", ["/", "/books/:bookId"]);
const InterviewPage = page(() => import("../features/interview/InterviewPage"), "InterviewPage", [
  "/interview",
]);
const RemovalPage = page(() => import("../features/interview/RemovalPage"), "RemovalPage", [
  "/my-book/remove/:chapterId",
]);
const MeetingPage = page(() => import("../features/meetings/MeetingPage"), "MeetingPage", [
  "/checkouts/:checkoutId/meeting",
]);
const MessagesPage = page(() => import("../features/messaging/MessagesPage"), "MessagesPage", [
  "/checkouts/:checkoutId/messages",
]);
const TermsPage = page(() => import("../features/legal/TermsPage"), "TermsPage", ["/terms"]);
const PrivacyPage = page(() => import("../features/legal/PrivacyPage"), "PrivacyPage", ["/privacy"]);

function PreloadPages() {
  const { user } = useAuth();
  const member = useRef(false);
  member.current = Boolean(user);
  useEffect(() => {
    const ahead = (event: Event) => {
      const link =
        event.target instanceof Element ? event.target.closest<HTMLAnchorElement>("a[href]") : null;
      if (!link || link.origin !== window.location.origin) return;
      // A fixed path before a pattern ("/checkouts/past-meets" before "/checkouts/:checkoutId").
      const matching = byPath.filter(([path]) => matchPath(path, link.pathname));
      const found = matching.find(([path]) => !path.includes(":")) ?? matching[0];
      found?.[1]().catch(() => undefined);
      if (!member.current) return;
      for (const [path, warm] of warmers) if (matchPath(path, link.pathname)) warm().catch(() => undefined);
    };
    const events = ["pointerover", "focusin", "pointerdown"] as const;
    for (const name of events) document.addEventListener(name, ahead, { capture: true, passive: true });
    return () => {
      for (const name of events) document.removeEventListener(name, ahead, { capture: true });
    };
  }, []);
  useEffect(() => {
    let live = true;
    const start = () => {
      for (const load of loaders) load().catch(() => undefined);
    };
    // After the first screen, which would otherwise share a slow connection with all of them. Called on window, as
    // browsers require; Safari has no idle callback, so it waits a moment instead.
    afterFirstScreen().then(() => {
      if (!live) return;
      if ("requestIdleCallback" in window) window.requestIdleCallback(start);
      else setTimeout(start, 1500);
    });
    return () => {
      live = false;
    };
  }, []);
  // A member's other tabs, read quietly once the first screen is up.
  const signedIn = Boolean(user);
  useEffect(() => {
    if (!signedIn) return;
    let live = true;
    afterFirstScreen().then(() => {
      if (!live) return;
      for (const [, warm] of warmers) warm().catch(() => undefined);
    });
    return () => {
      live = false;
    };
  }, [signedIn]);
  return null;
}

// Every page is registered here. Feature folders own their pages; this file only wires URLs.
export function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <LoadingGate>
          <PreloadPages />
          <Suspense fallback={<PageLoading />}>
            <Routes>
              <Route element={<SignedOutOnly />}>
                <Route path="/sign-in" element={<AuthPage mode="sign-in" />} />
                <Route path="/sign-up" element={<AuthPage mode="sign-up" />} />
                <Route path="/verify" element={<VerifyPage />} />
                <Route path="/reset-password" element={<ResetPasswordPage />} />
              </Route>
              {/* The shelf and its books are open to visitors (open browsing, Josef 2026-12-06); everything else
                  still needs an account. */}
              <Route element={<AppShell />}>
                <Route path="/" element={<ShelfPage />} />
                <Route path="/books/:bookId" element={<ShelfPage />} />
                <Route path="/terms" element={<TermsPage />} />
                <Route path="/privacy" element={<PrivacyPage />} />
                <Route
                  element={
                    <RequireAuth>
                      <Outlet />
                    </RequireAuth>
                  }
                >
                  <Route path="/my-book" element={<MyBookPage />} />
                  <Route path="/checkouts" element={<CheckoutsPage />} />
                  <Route path="/checkouts/past-meets" element={<PastMeetsAll />} />
                  <Route path="/checkouts/:checkoutId" element={<CheckoutRoom />} />
                  <Route path="/checkouts/new/:bookId" element={<CheckOutPage />} />
                  <Route path="/checkouts/:checkoutId/meeting" element={<MeetingPage />} />
                  <Route path="/checkouts/:checkoutId/messages" element={<MessagesPage />} />
                  <Route path="/past-meets" element={<PastMeetsPage />} />
                  {/* Settings lives under the book now (docs/design/system.md, "your book and settings, one page"). */}
                  <Route path="/settings" element={<Navigate to="/my-book#settings" replace />} />
                </Route>
                {/* An address that isn't anything says so, under the header (ErrorPages, Josef 2026-12-07); it no
                    longer drops you on the shelf. */}
                <Route path="*" element={<ErrorPage kind="lost" />} />
              </Route>
              <Route
                path="/interview"
                element={
                  <RequireAuth>
                    <InterviewPage />
                  </RequireAuth>
                }
              />
              <Route
                path="/my-book/remove/:chapterId"
                element={
                  <RequireAuth>
                    <RemovalPage />
                  </RequireAuth>
                }
              />
              {/* Dev only: SparkButton before the reader's book page mounts it. */}
              {import.meta.env.DEV && <Route path="/dev/spark" element={<SparkPreviewPage />} />}
            </Routes>
          </Suspense>
        </LoadingGate>
      </BrowserRouter>
    </AuthProvider>
  );
}
