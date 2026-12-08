import { Navigate, useParams } from "react-router-dom";

// The meeting lives on the checkout's own page now (12-07); an old link lands there.
export function MeetingPage() {
  const { checkoutId = "" } = useParams();
  return <Navigate to={`/checkouts/${encodeURIComponent(checkoutId)}`} replace />;
}
