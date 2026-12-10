import { type CSSProperties, type ReactNode, useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import { type PageErrorKind, pageErrorKind, requestRef } from "../../api/errors";
import { readAndRemember, recall } from "../../api/remember";
import type { components } from "../../api/schema";
import { artFor } from "../../ui/art/bookArt";
import { ErrorPage } from "../../ui/ErrorPage";
import { PageLoading } from "../../ui/Loading";
import { usePageTitle } from "../../ui/usePageTitle";
import { useAuth } from "../auth/AuthProvider";
import { BookObject } from "../discovery/BookObject";
import { downloadInvite } from "../meetings/invite";
import { useDesigns } from "./bookDesigns";
import { CALENDAR, PERSON, shownBook, VIDEO } from "./Rail";
import { attempt } from "./Thread";
import { clock, dayAt, longDay, monthDay, parseApiDate, sameDay, shortDay, span } from "./time";
import { type Checkout, firstName, fromLending, fromReading } from "./useCheckout";
import "./Checkout.css";

// Checkouts, option C, "next up first" (board CheckoutsIndex, Josef 2026-12-07): the private turn figures on the
// heading line, the next reading as the one hero, every other checkout as a block (your turn, their turn, closed),
// and Past meets as the last section, both sides. No red on this page.

type PastMeet = components["schemas"]["PastMeet"];
type Closed = components["schemas"]["ClosedNotice"];
type Data = {
  checkouts: Checkout[];
  yourTurn: number;
  theirTurn: number;
  closed: Closed[];
  past: PastMeet[];
  /** The hero: the API's choice of the next reading, or a reading just over waiting for Did you meet? */
  next: string | null;
};

const SOON_MS = 10 * 60_000;
/** A reading is half an hour. */
const READING_MINUTES = 30;
const PAST_SHOWN = 6;

const MEMORY = "checkouts";

type Read = { data: Data } | { data: null; kind: PageErrorKind; ref: string | null };

async function readCheckouts(): Promise<Read> {
  const [{ data: mine, error, response }, { data: past }] = await Promise.all([
    api.GET("/checkouts"),
    api.GET("/checkouts/past-meets"),
  ]);
  if (!mine) return { data: null, kind: pageErrorKind(error, response), ref: requestRef(response) };
  return {
    data: {
      checkouts: [...mine.reading.map(fromReading), ...mine.lending.map(fromLending)],
      yourTurn: mine.your_turn ?? 0,
      theirTurn: mine.their_turn ?? 0,
      closed: mine.closed ?? [],
      past: past ?? [],
      next: mine.next_reading ?? null,
    },
  };
}

/** One read at a time, kept only when it brought the page (api/remember.ts). */
async function fetchCheckouts(): Promise<Read> {
  let failure: Read | null = null;
  const data = await readAndRemember(MEMORY, async () => {
    const read = await readCheckouts();
    if (!read.data) failure = read;
    return read.data;
  });
  return data ? { data } : (failure ?? { data: null, kind: "offline", ref: null });
}

/** Read ahead of the click (app/App.tsx). */
export function preloadCheckouts(): void {
  if (!recall(MEMORY)) fetchCheckouts().catch(() => undefined);
}

export function CheckoutsPage() {
  usePageTitle("Checkouts");
  const [data, setData] = useState<Data | null>(() => recall<Data>(MEMORY));
  const [failed, setFailed] = useState<{ kind: PageErrorKind; ref: string | null } | null>(null);

  const load = useCallback(async () => {
    setFailed(null);
    try {
      const read = await fetchCheckouts();
      if (!read.data) return setFailed({ kind: read.kind, ref: read.ref });
      setData(read.data);
    } catch {
      setFailed({ kind: "offline", ref: null });
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const designs = useDesigns([
    ...(data?.checkouts ?? []).map((checkout) =>
      shownBook(checkout)?.design === undefined ? shownBook(checkout)?.id : null,
    ),
  ]);

  if (failed && !data) return <ErrorPage kind={failed.kind} refId={failed.ref} onRetry={() => void load()} />;
  if (!data) return <IndexLoading />;

  const now = new Date();
  const live = data.checkouts.filter((checkout) => checkout.ended !== "met" && checkout.step !== "past_meet");
  const hero = live.find((checkout) => checkout.id === data.next && checkout.meetingStart) ?? null;
  const blocks = live.filter((checkout) => checkout !== hero).sort(byTurn);
  const nothing = !live.length && !data.past.length && !data.closed.length;

  return (
    <div className="shell-page ix">
      <div className="ix-top">
        <h1 className="ix-h">Checkouts</h1>
        <div className="ix-figs">
          {data.yourTurn > 0 && (
            <span className="ix-fig">
              <i>Your turn</i>
              <b>{data.yourTurn}</b>
            </span>
          )}
          {data.theirTurn > 0 && (
            <span className="ix-fig">
              <i>Their turn</i>
              <b>{data.theirTurn}</b>
            </span>
          )}
        </div>
      </div>
      {data.closed.map((notice) => (
        <p key={notice.id} className="ix-closed">
          A checkout with {notice.other_name} was closed.
          <button
            type="button"
            className="ix-x"
            aria-label="Dismiss"
            onClick={async () => {
              const failure = await attempt(() =>
                api.POST("/checkouts/{checkout_id}/hide", { params: { path: { checkout_id: notice.id } } }),
              );
              if (!failure) void load();
            }}
          >
            ×
          </button>
        </p>
      ))}
      {nothing ? (
        <div className="ix-hero ix-empty">
          <div className="ix-hero-l" style={{ "--fc": "var(--rule)" } as CSSProperties}>
            <span className="rl-floor" aria-hidden="true" />
          </div>
          <div className="ix-hero-r">
            <p className="ix-date">No checkouts yet.</p>
            <div className="ix-acts">
              <Link className="button button-secondary" to="/">
                Browse the shelf
              </Link>
            </div>
          </div>
        </div>
      ) : (
        hero && <Hero checkout={hero} designs={designs} now={now} reload={load} />
      )}
      {blocks.length > 0 && (
        <div className="ix-blocks">
          {blocks.map((checkout) => (
            <Block key={checkout.id} checkout={checkout} designs={designs} reload={load} />
          ))}
        </div>
      )}
      {data.past.length > 0 && <PastShelf past={data.past.slice(0, PAST_SHOWN)} all />}
    </div>
  );
}

// Waits like any page: hidden, with the Librarian fetching if it's slow (ui/Loading.tsx).
function IndexLoading() {
  return <PageLoading />;
}

function rank(checkout: Checkout): number {
  if (checkout.ended || checkout.step === "closed") return 3;
  if (checkout.turn === "yours") return 0;
  if (checkout.turn === "theirs") return 1;
  return 2;
}

function byTurn(a: Checkout, b: Checkout): number {
  return rank(a) - rank(b);
}

function Cover({ checkout, designs }: { checkout: Checkout; designs: Map<string, string | null> }) {
  const { user } = useAuth();
  const book = shownBook(checkout);
  if (!book) return <span className="ix-nobook" />;
  const known = book.design !== undefined || designs.has(book.id);
  if (!known) return <span className="ix-nobook" />;
  const design = book.design !== undefined ? book.design : designs.get(book.id);
  // The author's own book stands in when the reader's isn't on the shelf: it carries the author's own name.
  const name =
    checkout.role === "author" && !checkout.readerBook ? (user?.full_name ?? "") : checkout.otherName;
  return <BookObject id={book.id} design={design} book={{ title: book.title, authorName: name }} />;
}

function halo(checkout: Checkout, designs: Map<string, string | null>): string {
  const book = shownBook(checkout);
  if (!book) return "var(--rule)";
  return artFor(book.id, book.design !== undefined ? book.design : designs.get(book.id)).halo;
}

function Hero({
  checkout,
  designs,
  now,
  reload,
}: {
  checkout: Checkout;
  designs: Map<string, string | null>;
  now: Date;
  reload: () => Promise<void>;
}) {
  const [problem, setProblem] = useState<string | null>(null);
  const [downloaded, setDownloaded] = useState(false);
  const start = checkout.meetingStart as Date;
  const minutes = READING_MINUTES;
  const until = new Date(start.getTime() + minutes * 60_000);
  const to = `/checkouts/${checkout.id}`;
  const link = checkout.meetingLink;
  const where = link ? linkWord(link) : checkout.meetingPlace;
  const other = firstName(checkout.otherName);
  const soon = start.getTime() - now.getTime() <= SOON_MS;
  const asking = checkout.step === "did_you_meet";

  async function answer(value: "met" | "not_yet" | "no") {
    const failure = await attempt(() =>
      api.POST("/checkouts/{checkout_id}/met", {
        params: { path: { checkout_id: checkout.id } },
        body: { answer: value },
      }),
    );
    if (failure) return setProblem(failure);
    void reload();
  }

  let body: ReactNode;
  if (asking) {
    body = (
      <>
        <p className="ix-date">Did you meet {other}?</p>
        <div className="ix-acts">
          <button type="button" className="button button-secondary" onClick={() => answer("met")}>
            Yes, we met
          </button>
          <button type="button" className="button button-secondary" onClick={() => answer("not_yet")}>
            Not yet
          </button>
          <button type="button" className="button button-secondary" onClick={() => answer("no")}>
            No
          </button>
        </div>
      </>
    );
  } else if (soon) {
    const left = Math.max(0, Math.ceil((start.getTime() - now.getTime()) / 60_000));
    body = (
      <>
        <p className="ix-eye">
          {left > 0 ? `Starts in ${left} ${left === 1 ? "minute" : "minutes"}` : "Now"}
          {checkout.newMessages && <span className="ix-chip">New message</span>}
        </p>
        <p className="ix-date">Today, {clock(start)}</p>
        <p className="ix-when">
          Until {clock(until).replace(/\s?[AP]M$/, "")}
          {where ? ` · ${where}` : ""}
        </p>
        <p className="ix-who">
          {PERSON}
          {checkout.otherName}
        </p>
        <div className="ix-acts">
          {link ? (
            <a className="button button-secondary" href={link} target="_blank" rel="noreferrer">
              {VIDEO}
              Join the call
            </a>
          ) : null}
          <Link className="button button-quiet" to={to}>
            Open the conversation
          </Link>
        </div>
      </>
    );
  } else {
    body = (
      <>
        <p className="ix-eye">
          Next reading
          {checkout.newMessages && <span className="ix-chip">New message</span>}
        </p>
        <p className="ix-date">{sameDay(start, now) ? `Today, ${clock(start)}` : longDay(start)}</p>
        <p className="ix-when">
          {span(start, minutes)}
          {where ? ` · ${where}` : ""}
        </p>
        <p className="ix-who">
          {PERSON}
          {checkout.otherName}
        </p>
        <div className="ix-acts">
          <Link className="button button-secondary" to={to}>
            Open the conversation
          </Link>
          <button
            type="button"
            className="button button-quiet"
            onClick={async () => {
              const failure = await downloadInvite(checkout.id);
              setProblem(failure);
              if (!failure) setDownloaded(true);
            }}
          >
            {CALENDAR}
            {checkout.calendarStale && !downloaded ? "Update my calendar" : "Add to my calendar"}
          </button>
        </div>
      </>
    );
  }
  return (
    <section className="ix-hero" aria-label="Next reading">
      <Link
        className="ix-hero-l"
        to={to}
        tabIndex={-1}
        style={{ "--fc": halo(checkout, designs) } as CSSProperties}
      >
        <span className="rl-floor" aria-hidden="true" />
        <span className="rl-stand">
          <Cover checkout={checkout} designs={designs} />
        </span>
      </Link>
      <div className="ix-hero-r">
        {body}
        {problem && (
          <p role="alert" className="cd-err">
            {problem}
          </p>
        )}
      </div>
    </section>
  );
}

function linkWord(link: string): string {
  try {
    const host = new URL(link).hostname.replace(/^www\./, "");
    if (host === "meet.google.com") return "Google Meet";
    if (host.endsWith("zoom.us")) return "Zoom";
    return host;
  } catch {
    return "Video call";
  }
}

/** The block's one line: the step, in bold on your turn; what you last did on theirs. */
function footLine(checkout: Checkout): string {
  if (checkout.ended) return endLine(checkout);
  const at = checkout.stepAt;
  switch (checkout.step) {
    case "answer":
      return at ? `Answer by ${shortDay(at)}` : "Answer";
    case "asked":
      return `You asked on ${shortDay(at ?? checkout.createdAt)}.`;
    case "share_times":
      return "Share when you’re free";
    case "waiting_for_times":
      return "";
    case "pick_time":
      return "Pick a time";
    case "shared_times":
      return "You shared when you’re free.";
    case "scheduled":
      return at ? dayAt(at) : "";
    case "did_you_meet":
      return at ? `Answer by ${shortDay(at)}` : "Did you meet?";
    default:
      return endLine(checkout);
  }
}

/** What a closed block says (the ends table, worded for this viewer). */
function endLine(checkout: Checkout): string {
  const other = firstName(checkout.otherName);
  const by = checkout.cancelledBy === "them" ? other : "You";
  switch (checkout.ended) {
    case "checkout_cancelled":
      return `${by} cancelled the checkout.`;
    case "meeting_cancelled":
      return `${by} cancelled the meeting.`;
    case "didnt_meet":
    case "unanswered":
      return "You didn’t meet.";
    case "closed":
      return checkout.youReported ? "You reported a problem." : "This conversation is closed.";
    default:
      return "This book isn’t available right now.";
  }
}

function Block({
  checkout,
  designs,
  reload,
}: {
  checkout: Checkout;
  designs: Map<string, string | null>;
  reload: () => Promise<void>;
}) {
  const closed = rank(checkout) === 3;
  const chip = closed
    ? "Closed"
    : checkout.turn === "yours"
      ? "Your turn"
      : checkout.turn === "theirs"
        ? "Their turn"
        : null;
  const title = shownBook(checkout)?.title ?? checkout.bookTitle;
  const line = footLine(checkout);
  return (
    <div
      className="ix-block"
      data-closed={closed || undefined}
      style={{ "--fc": halo(checkout, designs) } as CSSProperties}
    >
      <Link className="ix-block-a" to={`/checkouts/${checkout.id}`}>
        <span className="ix-small">
          <Cover checkout={checkout} designs={designs} />
        </span>
        <span className="ix-block-t">
          {chip && (
            <span className="ix-turn" data-turn={closed ? "closed" : checkout.turn}>
              {chip}
            </span>
          )}
          <b className="ix-title">{title}</b>
          <span className="ix-who">
            {PERSON}
            {checkout.otherName}
          </span>
          {line && (
            <span className="ix-foot" data-bold={checkout.turn === "yours" || undefined}>
              {line}
              {checkout.newMessages && <span className="ix-chip">New message</span>}
            </span>
          )}
        </span>
        {!closed && (
          <svg className="ix-arrow" viewBox="0 0 16 16" aria-hidden="true">
            <path d="m6 3 5 5-5 5" fill="none" stroke="currentColor" strokeWidth="2" />
          </svg>
        )}
      </Link>
      {closed && (
        <button
          type="button"
          className="ix-x"
          aria-label={`Remove ${title}`}
          onClick={async () => {
            const failure = await attempt(() =>
              api.POST("/checkouts/{checkout_id}/hide", { params: { path: { checkout_id: checkout.id } } }),
            );
            if (!failure) void reload();
          }}
        >
          ×
        </button>
      )}
    </div>
  );
}

/** Past meets: the other person's covers on the bay shelf, one shelf per month, its name over the first book. */
export function PastShelf({ past, all = false }: { past: PastMeet[]; all?: boolean }) {
  return (
    <section className="pm" id="past-meets" aria-labelledby="past-meets-h">
      <div className="shelf-head pm-head">
        <h2 id="past-meets-h" className="shelf-name pm-h">
          Past meets
        </h2>
        {all && <Link to="/checkouts/past-meets">Show all</Link>}
      </div>
      <PastRow past={past} />
    </section>
  );
}

/** `stacked`: the whole list (CheckoutsPast), a shelf under each month; on the index the months share one row. */
export function PastRow({ past, stacked = false }: { past: PastMeet[]; stacked?: boolean }) {
  // Newest first, as they come: a month's meets are next to each other.
  const months: { label: string; meets: PastMeet[] }[] = [];
  for (const meet of past) {
    const label = parseApiDate(meet.met_on).toLocaleDateString("en-US", { month: "long" });
    const last = months.at(-1);
    if (last?.label === label) last.meets.push(meet);
    else months.push({ label, meets: [meet] });
  }
  return (
    <div className="pm-row" data-stacked={stacked || undefined}>
      {months.map((month) => (
        <div key={`${month.label}-${month.meets[0]?.checkout_id}`} className="pm-month">
          <p className="pm-month-h">{month.label}</p>
          <div className="pm-books">
            {month.meets.map((meet) => {
              const design = meet.other_book?.design;
              const id = meet.other_book?.id ?? meet.checkout_id;
              return (
                <Link
                  key={meet.checkout_id}
                  className="pm-book"
                  to={`/checkouts/${meet.checkout_id}`}
                  aria-label={`${meet.other_name}, ${monthDay(parseApiDate(meet.met_on))}`}
                >
                  {/* Everyone who checks out has a book of their own (12-08), so only a book deleted since the
                      meet is missing: its place keeps a cover lettered with the person's name alone. */}
                  <BookObject
                    id={id}
                    design={design}
                    book={{ title: meet.other_book?.title ?? "", authorName: meet.other_name }}
                    rise
                  />
                </Link>
              );
            })}
          </div>
          <div className="ledge ledge-bay" />
        </div>
      ))}
    </div>
  );
}
