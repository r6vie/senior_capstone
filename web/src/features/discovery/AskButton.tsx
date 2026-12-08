import { Link } from "react-router-dom";
import { useAuth } from "../auth/AuthProvider";
import { setJoinReturn } from "../auth/joinReturn";

/** "Ask to check out" on an open book. A member goes to the book's request; a visitor joins first and lands back on it
 *  (open browsing, Josef 2026-12-06): over the book in a sheet on a phone (`onJoin`), on the join page on desktop.
 *  A book that can't be checked out (unclaimed or a sample: the API's `can_check_out`) shows it, disabled
 *  (Josef, 2026-12-07). */
export function AskButton({
  bookId,
  canCheckOut,
  onNavigate,
  onJoin,
}: {
  bookId: string;
  canCheckOut: boolean;
  onNavigate?: () => void;
  onJoin?: () => void;
}) {
  const { user, unsure } = useAuth();
  if (!canCheckOut)
    return (
      <button type="button" className="button button-primary" disabled>
        Ask to check out
      </button>
    );
  // Unsure whether this is a member: their request page, which says what's wrong and comes back by itself, never Join.
  if (user || unsure)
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
