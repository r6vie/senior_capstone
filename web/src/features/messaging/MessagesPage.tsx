import { Navigate, useParams } from "react-router-dom";

// The conversation lives on the checkout's own page now (12-07); an old link lands there.
export function MessagesPage() {
  const { checkoutId = "" } = useParams();
  return <Navigate to={`/checkouts/${encodeURIComponent(checkoutId)}`} replace />;
}
