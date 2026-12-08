import { Link } from "react-router-dom";
import { useAuth } from "../auth/AuthProvider";
import { setJoinReturn } from "../auth/joinReturn";

/** "Ask to check out" on an open book. A member goes to the book's request; a visitor joins first and lands back on it
 *  (open browsing, Josef 2026-12-06): over the book in a sheet on a phone (`onJoin`), on the join page on desktop.
 *  A book whose author hasn't joined yet can't be checked out (Josef, 2026-12-07): the button shows, disabled. */
export function AskButton({
  bookId,
  unclaimed = false,
  onNavigate,
  onJoin,
}: {
  bookId: string;
  unclaimed?: boolean;
  onNavigate?: () => void;
  onJoin?: () => void;
}) {
  const { user } = useAuth();
  if (unclaimed)
    return (
      <button type="button" className="button button-primary" disabled>
        Ask to check out
      </button>
    );
  if (user)
    return (
      <Link
        to={`/checkouts/new/${encodeURIComponent(bookId)}`}
        className="button button-primary"
        onClick={onNavigate}
      >
        Ask to check out
      </Link>
    );
  if (onJoin)
    return (
      <button
        type="button"
        className="button button-primary"
        onClick={() => {
          setJoinReturn({ kind: "checkout", bookId });
          onJoin();
        }}
      >
        Ask to check out
      </button>
    );
  return (
    <Link
      to="/sign-up"
      className="button button-primary"
      onClick={() => {
        setJoinReturn({ kind: "checkout", bookId });
        onNavigate?.();
      }}
    >
      Ask to check out
    </Link>
  );
}
