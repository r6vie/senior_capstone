import { type CSSProperties, type ReactNode, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import { errorMessage, NO_CONNECTION } from "../../api/errors";
import { artFor } from "../../ui/art/bookArt";
import { useAuth } from "../auth/AuthProvider";
import { BookObject } from "../discovery/BookObject";
import { downloadInvite } from "../meetings/invite";
import { attempt } from "./Thread";
import { clock, longDay, parseApiDate, sameDay, span } from "./time";
import { type Checkout, firstName, type Meeting } from "./useCheckout";

// The left rail of a checkout (boards Checkout1–7): the title card (with contact details after the yes), one
// status card for where things stand, and the other person's book standing on a floor of its colour.

export const PERSON = (
  <svg viewBox="0 0 20 20" aria-hidden="true">
    <circle cx="10" cy="6.5" r="3.5" fill="none" stroke="currentColor" strokeWidth="2" />
    <path
      d="M3.5 17.5c.8-3.6 3.4-5.5 6.5-5.5s5.7 1.9 6.5 5.5"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
    />
  </svg>
);
const MAIL = (
  <svg viewBox="0 0 20 20" aria-hidden="true">
    <rect x="2.5" y="4.5" width="15" height="11" rx="1" fill="none" stroke="currentColor" strokeWidth="2" />
    <path d="m3 5.5 7 5.5 7-5.5" fill="none" stroke="currentColor" strokeWidth="2" />
  </svg>
);
export const VIDEO = (
  <svg viewBox="0 0 20 20" aria-hidden="true">
    <rect x="2" y="5" width="11" height="10" rx="1.5" fill="none" stroke="currentColor" strokeWidth="2" />
    <path d="m13 9 5-3v8l-5-3" fill="none" stroke="currentColor" strokeWidth="2" strokeLinejoin="round" />
  </svg>
);
const PIN = (
  <svg viewBox="0 0 20 20" aria-hidden="true">
    <path
      d="M10 18s5.5-5.2 5.5-9.5a5.5 5.5 0 0 0-11 0C4.5 12.8 10 18 10 18Z"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
    />
    <circle cx="10" cy="8.5" r="2" fill="currentColor" />
  </svg>
);
const PENCIL = (
  <svg viewBox="0 0 20 20" aria-hidden="true">
    <path
      d="M13.5 3.5 16.5 6.5 7 16H4v-3z"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinejoin="round"
    />
  </svg>
);
export const CALENDAR = (
  <svg viewBox="0 0 20 20" aria-hidden="true">
    <rect x="3" y="4.5" width="14" height="12.5" rx="1" fill="none" stroke="currentColor" strokeWidth="2" />
    <path d="M3 8.5h14M7 2.5v4M13 2.5v4" fill="none" stroke="currentColor" strokeWidth="2" />
  </svg>
);

/** The book a checkout shows: the other person's (the author's, or the reader's own if they have one). */
export function shownBook(checkout: Checkout): { id: string; design?: string | null; title: string } | null {
  if (checkout.role === "author" && checkout.readerBook) {
    return {
      id: checkout.readerBook.id,
      design: checkout.readerBook.design ?? null,
      title: checkout.readerBook.title,
    };
  }
  return checkout.bookId
    ? { id: checkout.bookId, design: checkout.bookDesign, title: checkout.bookTitle }
    : null;
}

export function TitleCard({ checkout }: { checkout: Checkout }) {
  const title = shownBook(checkout)?.title ?? checkout.bookTitle;
  return (
    <div className="cd cd-title">
      <h1 className="cd-t">{title}</h1>
      <p className="cd-n">
        {PERSON}
        {checkout.otherName}
      </p>
      {checkout.contact && (
        <p className="cd-c">
          {MAIL}
          <a href={`mailto:${checkout.contact.email}`}>{checkout.contact.email}</a>
        </p>
      )}
    </div>
  );
}

/** A status card: an eyebrow and a serif line, with a grey foot when there's something to do. */
export function StatusCard({ eyebrow, line, foot }: { eyebrow?: string; line: string; foot?: ReactNode }) {
  return (
    <div className="cd">
      <div className="cd-b">
        {eyebrow && <p className="cd-e">{eyebrow}</p>}
        <p className="cd-big">{line}</p>
      </div>
      {foot && <div className="cd-f">{foot}</div>}
    </div>
  );
}

/** "Check out again": a new checkout of the same book (the shared-thread re-checkout isn't approved). */
export function AgainLink({ bookId }: { bookId: string }) {
  return (
    <Link className="button button-primary cd-go" to={`/checkouts/new/${encodeURIComponent(bookId)}`}>
      Check out again
    </Link>
  );
}

function linkName(link: string): string {
  try {
    const host = new URL(link).hostname.replace(/^www\./, "");
    if (host === "meet.google.com") return "Google Meet";
    if (host.endsWith("zoom.us")) return "Zoom";
    if (host.endsWith("teams.microsoft.com") || host.endsWith("teams.live.com")) return "Microsoft Teams";
    return host;
  } catch {
    return link;
  }
}

/** "Thu, Dec 10" */
function shortWeekday(date: Date): string {
  return date.toLocaleDateString("en-US", { weekday: "short", month: "short", day: "numeric" });
}

/** Join the call opens this long before the start (D4). */
const JOIN_FROM_MS = 10 * 60_000;

/** The confirmed meeting (B5, C2, D1–D5): the day in the serif, the time, where, and the calendar file; on the
 *  day, Join the call. */
export function TimeCard({
  checkout,
  meeting,
  onMeeting,
  now = new Date(),
  narrow = false,
}: {
  checkout: Checkout;
  meeting: Meeting;
  onMeeting: (meeting: Meeting) => void;
  now?: Date;
  /** H2: in the conversation on a phone, it says Confirmed and the length. */
  narrow?: boolean;
}) {
  const start = parseApiDate(meeting.start as string);
  const today = sameDay(start, now);
  const [editing, setEditing] = useState(false);
  const [inPerson, setInPerson] = useState(false);
  const [value, setValue] = useState("");
  const [problem, setProblem] = useState<string | null>(null);
  // The API knows whether the invite was downloaded since the time last changed (C2); a download here counts at once.
  const [downloadedFor, setDownloadedFor] = useState<string | null>(null);
  const link = meeting.video_link;
  const place = meeting.place_note;
  const where = !editing && (link || place);

  async function save(text: string) {
    const clean = text.trim();
    if (!clean) return;
    const body = inPerson
      ? { video_link: null, place_note: clean }
      : { video_link: /^https?:\/\//i.test(clean) ? clean : `https://${clean}`, place_note: null };
    setProblem(null);
    try {
      const { data, error } = await api.PUT("/meetings/{checkout_id}/details", {
        params: { path: { checkout_id: checkout.id } },
        body,
      });
      if (!data) return setProblem(errorMessage(error));
      onMeeting(data);
      setEditing(false);
    } catch {
      setProblem(errorMessage(NO_CONNECTION));
    }
  }

  async function calendar() {
    const failure = await downloadInvite(checkout.id);
    setProblem(failure);
    if (!failure) setDownloadedFor(meeting.start);
  }

  // Dismissed for this time only: a changed time asks again.
  const dismissKey = `trove_calendar_dismissed:${checkout.id}`;
  const [dismissedFor, setDismissedFor] = useState(() => {
    try {
      return localStorage.getItem(dismissKey);
    } catch {
      return null;
    }
  });
  const stale = meeting.calendar_stale && downloadedFor !== meeting.start;
  const dismissed = dismissedFor === meeting.start && !stale;
  function dismiss() {
    setDismissedFor(meeting.start);
    try {
      localStorage.setItem(dismissKey, meeting.start as string);
    } catch {
      // Storage blocked: dismissed until the page reloads.
    }
  }
  const calendarWord = stale ? "Update my calendar" : "Add to my calendar";
  const joinable = start.getTime() - now.getTime() <= JOIN_FROM_MS;
  const join =
    link && joinable ? (
      <a className="button button-primary cd-go" href={link} target="_blank" rel="noreferrer">
        {VIDEO}
        Join the call
      </a>
    ) : (
      <button type="button" className="button button-primary cd-go" disabled>
        {VIDEO}
        Join the call
      </button>
    );

  return (
    <div className="cd cd-time">
      <div className="cd-b">
        {narrow ? (
          <>
            <p className="cd-e">Confirmed</p>
            <p className="cd-big">
              {today ? `Today, ${clock(start)}` : `${shortWeekday(start)}, ${clock(start)}`}
            </p>
            <p className="cd-sub">{meeting.minutes} minutes</p>
          </>
        ) : (
          <>
            <p className="cd-big">{today ? `Today, ${span(start, meeting.minutes)}` : longDay(start)}</p>
            {!today && <p className="cd-sub">{span(start, meeting.minutes)}</p>}
          </>
        )}
        <div className="cd-where">
          {where ? (
            <>
              <span className="cd-w">
                {link ? VIDEO : PIN}
                {link ? (
                  <a href={link} target="_blank" rel="noreferrer">
                    {linkName(link)}
                  </a>
                ) : (
                  <span>{place}</span>
                )}
              </span>
              <button
                type="button"
                className="cd-pencil"
                aria-label={link ? "Change the link" : "Change the place"}
                onClick={() => {
                  setInPerson(!link);
                  setValue(link ?? place ?? "");
                  setEditing(true);
                }}
              >
                {PENCIL}
              </button>
            </>
          ) : (
            <form
              className="cd-field"
              onSubmit={(event) => {
                event.preventDefault();
                void save(value);
              }}
            >
              <input
                // biome-ignore lint/a11y/noAutofocus: the pencil asked for this field
                autoFocus={editing}
                value={value}
                maxLength={inPerson ? 200 : 300}
                placeholder={inPerson ? "Where are you meeting?" : "Paste a video link"}
                aria-label={inPerson ? "Where are you meeting?" : "Paste a video link"}
                onChange={(event) => setValue(event.target.value)}
                onPaste={(event) => {
                  if (inPerson) return;
                  const pasted = event.clipboardData.getData("text");
                  if (pasted && !value) {
                    event.preventDefault();
                    setValue(pasted);
                    void save(pasted);
                  }
                }}
              />
              <button
                type="button"
                className="button button-quiet cd-swap"
                onClick={() => {
                  setInPerson(!inPerson);
                  setValue("");
                }}
              >
                {inPerson ? "Video link" : "In person"}
              </button>
            </form>
          )}
        </div>
        {problem && (
          <p role="alert" className="cd-err">
            {problem}
          </p>
        )}
      </div>
      {!(narrow && !today && dismissed) && (
        <div
          className="cd-f"
          data-split={today || undefined}
          data-dismissible={(narrow && !today) || undefined}
        >
          {today ? (
            <>
              {!place && join}
              <button type="button" className="button button-quiet" onClick={calendar}>
                {calendarWord}
              </button>
            </>
          ) : (
            <>
              <button type="button" className="button button-primary cd-go" onClick={calendar}>
                {CALENDAR}
                {calendarWord}
              </button>
              {/* H2: on a phone the calendar prompt is a non-urgent alert, so it can be put away (Josef). */}
              {narrow && (
                <button type="button" className="ix-x cd-x" aria-label="Dismiss" onClick={dismiss}>
                  ×
                </button>
              )}
            </>
          )}
        </div>
      )}
    </div>
  );
}

/** "Did you meet Ingrid?" (F1): three answers; the first Yes or No returns the copy. */
export function MeetCard({ checkout, onAnswered }: { checkout: Checkout; onAnswered: () => void }) {
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  async function answer(value: "met" | "not_yet" | "no") {
    setBusy(true);
    setProblem(null);
    const failure = await attempt(() =>
      api.POST("/checkouts/{checkout_id}/met", {
        params: { path: { checkout_id: checkout.id } },
        body: { answer: value },
      }),
    );
    setBusy(false);
    if (failure) return setProblem(failure);
    onAnswered();
  }
  return (
    <div className="cd">
      <div className="cd-b">
        <p className="cd-big cd-meet">Did you meet {firstName(checkout.otherName)}?</p>
        <div className="cd-ans">
          <button
            type="button"
            className="button button-secondary"
            disabled={busy}
            onClick={() => answer("met")}
          >
            Yes, we met
          </button>
          <button
            type="button"
            className="button button-secondary"
            disabled={busy}
            onClick={() => answer("not_yet")}
          >
            Not yet
          </button>
          <button
            type="button"
            className="button button-secondary"
            disabled={busy}
            onClick={() => answer("no")}
          >
            No
          </button>
        </div>
        {problem && (
          <p role="alert" className="cd-err">
            {problem}
          </p>
        )}
      </div>
    </div>
  );
}

/** The other person's book on a floor of its colour, at the rail's foot. */
export function RailBook({ checkout, designs }: { checkout: Checkout; designs: Map<string, string | null> }) {
  const { user } = useAuth();
  const book = shownBook(checkout);
  if (!book) return null;
  // The author's own book, when the reader has none, carries the author's own name.
  const ownBook = checkout.role === "author" && !checkout.readerBook;
  const authorName = ownBook ? (user?.full_name ?? "") : checkout.otherName;
  const design = book.design !== undefined ? book.design : designs.get(book.id);
  const known = book.design !== undefined || designs.has(book.id);
  const art = artFor(book.id, design);
  return (
    <div className="rl-book" style={{ "--fc": art.halo } as CSSProperties}>
      <span className="rl-floor" aria-hidden="true" />
      {known ? (
        <span className="rl-stand">
          <BookObject id={book.id} design={design} book={{ title: book.title, authorName }} />
        </span>
      ) : (
        <span className="rl-stand rl-wait" />
      )}
    </div>
  );
}
