import { type ReactNode, useRef } from "react";
import { type Location, Navigate, Outlet, useLocation } from "react-router-dom";
import { ErrorPage } from "../../ui/ErrorPage";
import { PageLoading } from "../../ui/Loading";
import { useAuth } from "./AuthProvider";

export function RequireAuth({ children }: { children: ReactNode }) {
  const { user, loading, sessionEnded, unreachable, retry } = useAuth();
  const location = useLocation();
  // The account check failed for a reason other than a 401: the member may well be signed in, so this is an error
  // page with a retry, never sign-in.
  if (!loading && !user && unreachable)
    return (
      <ErrorPage
        kind={unreachable.kind}
        refId={unreachable.ref}
        firstLookMs={unreachable.retryAfterMs}
        onRetry={() => void retry()}
        onBack={() => void retry()}
      />
    );
  // Sign-in brings the member back to this page afterwards, and says why they're there if the session ended.
  if (!loading && !user) return <Navigate to="/sign-in" replace state={{ from: location, sessionEnded }} />;
  // Signed in on this device: the page starts fetching now, alongside the account check, rather than after
  // it. The screen stays hidden until both are back (ui/Loading.tsx). The same shape either way, so the page
  // isn't rebuilt (and doesn't fetch again) when the check comes back.
  return (
    <>
      {loading && <PageLoading />}
      {children}
    </>
  );
}

/** The signed-out pages (sign in, join, confirm, reset). A member already signed in when one opens goes home, or back
 *  to the page that sent them (`from`), instead of a form that could start a second account (QC 2026-12-07). Only as
 *  the page opens: signing in on the page itself lands where the page sends them. */
export function SignedOutOnly() {
  const { user, loading } = useAuth();
  const location = useLocation();
  // Decided once, the first time the account check is back.
  const signedInOnArrival = useRef<boolean | null>(null);
  if (!loading && signedInOnArrival.current === null) signedInOnArrival.current = Boolean(user);
  if (loading && signedInOnArrival.current === null) return <PageLoading />;
  if (signedInOnArrival.current && user) {
    const from = (location.state as { from?: Location } | null)?.from;
    return <Navigate to={from ? `${from.pathname}${from.search}${from.hash}` : "/"} replace />;
  }
  return <Outlet />;
}
