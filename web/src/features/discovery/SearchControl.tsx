import type { RefObject } from "react";
import { useNavigate } from "react-router-dom";
import { setJoinReturn } from "../auth/joinReturn";
import { LibrarianSearch } from "./search/LibrarianSearch";

/** The header's search. A member searches with the Librarian, under the header (search/LibrarianSearch.tsx). Signed
 *  out, search needs an account (Josef 2026-12-06): it opens the same way, then asks the visitor to join while the
 *  Librarian browses the wheel (SearchVisitorA, Josef 2026-12-08). Joining from it lands back in search with the field
 *  focused and the words typed before joining. */
export function SearchControl({
  triggerRef,
  visitor = false,
  startQuery,
  open = false,
  onOpenChange = () => undefined,
}: {
  triggerRef: RefObject<HTMLInputElement | null>;
  visitor?: boolean;
  /** Back from joining through search: the words they had typed before joining. */
  startQuery?: string;
  /** Search is open: the header holds the search bar and the page under it steps away. */
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
}) {
  const navigate = useNavigate();
  return (
    <LibrarianSearch
      triggerRef={triggerRef}
      open={open}
      onOpenChange={onOpenChange}
      startQuery={startQuery}
      visitor={visitor}
      onJoin={(words) => {
        setJoinReturn({ kind: "search", query: words.trim() || undefined });
        navigate("/sign-up");
      }}
    />
  );
}
