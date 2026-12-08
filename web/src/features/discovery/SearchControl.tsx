import { type FormEvent, type RefObject, useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { useNavigate } from "react-router-dom";
import { Button } from "../../ui/Button";
import { setJoinReturn } from "../auth/joinReturn";
import { LibrarianSearch } from "./search/LibrarianSearch";
import "./SearchControl.css";

function Magnifier() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <circle cx="11" cy="11" r="7" />
      <path d="m20 20-3.5-3.5" />
    </svg>
  );
}

/** The header's search. A member searches with the Librarian, under the header (search/LibrarianSearch.tsx). Signed
 *  out, search needs an account, so the layer holds a Join panel where results would be (open browsing, Josef
 *  2026-12-06), and joining from it lands back in search with the field focused. */
export function SearchControl({
  triggerRef,
  visitor = false,
  startQuery,
  open = false,
  onOpenChange = () => undefined,
}: {
  triggerRef: RefObject<HTMLInputElement | null>;
  visitor?: boolean;
  /** Back from joining through the Join panel: the words they had typed before joining. */
  startQuery?: string;
  /** A member's search is open: the header holds the search bar and the page under it steps away. */
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
}) {
  if (!visitor)
    return (
      <LibrarianSearch
        triggerRef={triggerRef}
        open={open}
        onOpenChange={onOpenChange}
        startQuery={startQuery}
      />
    );
  return <VisitorSearch triggerRef={triggerRef} startQuery={startQuery} />;
}

/** Signed out: the field opens a layer whose Join panel stands where results would be. */
function VisitorSearch({
  triggerRef,
  startQuery,
}: {
  triggerRef: RefObject<HTMLInputElement | null>;
  startQuery?: string;
}) {
  const navigate = useNavigate();
  const dialog = useRef<HTMLDialogElement>(null);
  const field = useRef<HTMLInputElement>(null);
  const restoreFocus = useRef(true);
  const suppressOpen = useRef(false);
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState(startQuery ?? "");
  useEffect(() => {
    if (startQuery) setQuery(startQuery);
  }, [startQuery]);

  // In the layout pass, still inside the tap that opened it, so a phone raises its keyboard for the field; and the
  // field, not the dialog or its close button, is what the dialog focuses (audit M6).
  useLayoutEffect(() => {
    if (!open) return;
    const element = dialog.current;
    const previousOverflow = document.documentElement.style.overflow;
    field.current?.setAttribute("autofocus", "");
    if (element && !element.open) element.showModal();
    document.documentElement.style.overflow = "hidden";
    field.current?.focus();
    return () => {
      document.documentElement.style.overflow = previousOverflow;
    };
  }, [open]);

  function show() {
    if (suppressOpen.current) {
      suppressOpen.current = false;
      return;
    }
    setOpen(true);
  }

  function close(shouldRestoreFocus = true) {
    restoreFocus.current = shouldRestoreFocus;
    dialog.current?.close();
  }

  function join() {
    setJoinReturn({ kind: "search", query: query.trim() || undefined });
    close(false);
    navigate("/sign-up");
  }

  const overlay = open ? (
    <dialog
      ref={dialog}
      className="search-overlay"
      aria-label="Search books"
      onCancel={(event) => {
        event.preventDefault();
        close();
      }}
      onClose={() => {
        setOpen(false);
        if (restoreFocus.current) {
          suppressOpen.current = true;
          triggerRef.current?.focus();
          queueMicrotask(() => {
            suppressOpen.current = false;
          });
        }
      }}
    >
      <button type="button" className="search-close" aria-label="Close search" onClick={() => close()}>
        <span aria-hidden="true">×</span>
      </button>
      <div className="search-overlay-inner">
        <form className="search-overlay-form" onSubmit={(event: FormEvent) => event.preventDefault()}>
          <label htmlFor="book-search">Search Trove</label>
          <div className="search-overlay-field">
            <Magnifier />
            <input
              ref={field}
              id="book-search"
              type="search"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              onKeyDown={(event) => {
                // Esc clears the words first, then closes (UI Design 2026-12-08).
                if (event.key === "Escape" && query) {
                  event.preventDefault();
                  setQuery("");
                }
              }}
              placeholder="Search books and people"
              autoComplete="off"
              autoCapitalize="none"
              autoCorrect="off"
            />
            {query && (
              <button
                type="button"
                className="search-overlay-clear"
                aria-label="Clear search"
                onClick={() => {
                  setQuery("");
                  field.current?.focus();
                }}
              >
                <span aria-hidden="true">×</span>
              </button>
            )}
          </div>
        </form>
        <section className="search-join" aria-labelledby="search-join-line">
          <span className="caption">Search</span>
          <p id="search-join-line">Join Trove to search the library.</p>
          <Button onClick={join}>Join</Button>
        </section>
      </div>
    </dialog>
  ) : null;

  return (
    <>
      <label className="search">
        <Magnifier />
        <input
          ref={triggerRef}
          type="search"
          value={query}
          readOnly
          placeholder="Search books and people"
          aria-label="Search books and people"
          aria-keyshortcuts="/"
          aria-haspopup="dialog"
          onFocus={show}
          onClick={show}
        />
        <span className="search-key" aria-hidden="true">
          /
        </span>
      </label>
      {typeof document === "undefined" ? null : createPortal(overlay, document.body)}
    </>
  );
}
