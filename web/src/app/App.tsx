import { type ComponentType, lazy, Suspense, useEffect } from "react";
import { BrowserRouter, Navigate, Outlet, Route, Routes } from "react-router-dom";
import { AuthPage } from "../features/auth/AuthPage";
import { AuthProvider } from "../features/auth/AuthProvider";
import { RequireAuth, SignedOutOnly } from "../features/auth/RequireAuth";
import { ResetPasswordPage } from "../features/auth/ResetPasswordPage";
import { VerifyPage } from "../features/auth/VerifyPage";
import { SparkPreviewPage } from "../features/book/SparkPreviewPage";
import { AppShell } from "../ui/AppShell";
import { ErrorPage } from "../ui/ErrorPage";
import { afterFirstScreen, LoadingGate, PageLoading } from "../ui/Loading";

// Pages load their code when first opened, so the first screen downloads only what it needs; the rest
// are fetched quietly once it's up (with its pictures), so moving between pages doesn't wait on a download.
const loaders: (() => Promise<unknown>)[] = [];
function page<K extends string>(load: () => Promise<{ [key in K]: ComponentType }>, name: K) {
  loaders.push(load);
  return lazy(() => load().then((module) => ({ default: module[name] })));
}
const MyBookPage = page(() => import("../features/book/MyBookPage"), "MyBookPage");
const CheckOutPage = page(() => import("../features/checkouts/CheckOutPage"), "CheckOutPage");
const CheckoutsPage = page(() => import("../features/checkouts/CheckoutsPage"), "CheckoutsPage");
const CheckoutRoom = page(() => import("../features/checkouts/CheckoutRoom"), "CheckoutRoom");
const PastMeetsAll = page(() => import("../features/checkouts/PastMeetsPage"), "PastMeetsAll");
const PastMeetsPage = page(() => import("../features/checkouts/PastMeetsPage"), "PastMeetsPage");
const ShelfPage = page(() => import("../features/discovery/ShelfPage"), "ShelfPage");
const InterviewPage = page(() => import("../features/interview/InterviewPage"), "InterviewPage");
const RemovalPage = page(() => import("../features/interview/RemovalPage"), "RemovalPage");
const MeetingPage = page(() => import("../features/meetings/MeetingPage"), "MeetingPage");
const MessagesPage = page(() => import("../features/messaging/MessagesPage"), "MessagesPage");
const TermsPage = page(() => import("../features/legal/TermsPage"), "TermsPage");
const PrivacyPage = page(() => import("../features/legal/PrivacyPage"), "PrivacyPage");

function PreloadPages() {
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
