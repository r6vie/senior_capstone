import { type CSSProperties, type ReactNode, useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import type { components } from "../../api/schema";
import { artFor } from "../../ui/art/bookArt";
import { usePageTitle } from "../../ui/usePageTitle";
import { BookObject } from "../discovery/BookObject";
import { downloadInvite } from "../meetings/invite";
import { useDesigns } from "./bookDesigns";
import { CALENDAR, PERSON, shownBook, VIDEO } from "./Rail";
import { attempt } from "./Thread";
import { clock, dayAt, longDay, parseApiDate, sameDay, shortDay, span } from "./time";
import { type Checkout, firstName, fromLending, fromReading, type Meeting } from "./useCheckout";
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
};

const SOON_MS = 10 * 60_000;
const PAST_SHOWN = 6;

export function CheckoutsPage() {
  usePageTitle("Checkouts");
  const [data, setData] = useState<Data | null>(null);
  const [failed, setFailed] = useState(false);

  const load = useCallback(async () => {
    setFailed(false);
    try {
      const [{ data: mine }, { data: past }] = await Promise.all([
        api.GET("/checkouts"),
        api.GET("/checkouts/past-meets"),
      ]);
      if (!mine) return setFailed(true);
      setData({
        checkouts: [...mine.reading.map(fromReading), ...mine.lending.map(fromLending)],
        yourTurn: mine.your_turn ?? 0,
        theirTurn: mine.their_turn ?? 0,
        closed: mine.closed ?? [],
        past: past ?? [],
      });
    } catch {
      setFailed(true);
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

  if (failed && !data) {
    return (
      <div className="shell-page ix">
        <h1 className="ix-h">Checkouts</h1>
        <p className="ix-fail">We couldn't load your checkouts.</p>
        <button type="button" className="button button-secondary" onClick={() => void load()}>
          Try again
        </button>
      </div>
    );
  }
  if (!data) return <IndexLoading />;

  const now = new Date();
  const live = data.checkouts.filter((checkout) => checkout.step !== "past_meet");
  const hero = pickHero(live);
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
          Your checkout of {notice.book_title} was closed.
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

function IndexLoading() {
  return (
    <div className="shell-page ix" aria-busy="true">
      <p className="rp-hidden" role="status">
        Loading
      </p>
      <span className="sk sk-h" />
      <span className="sk sk-hero" />
      <div className="ix-blocks">
        <span className="sk sk-block" />
        <span className="sk sk-block" />
      </div>
    </div>
  );
}

/** The next reading: a time set and still ahead or under way, or Did you meet? after it. */
function pickHero(checkouts: Checkout[]): Checkout | null {
  const timed = checkouts.filter(
    (checkout) =>
      checkout.status === "accepted" &&
      checkout.meetingStart &&
      (checkout.step === "scheduled" ||
        (checkout.step === "did_you_meet" && checkout.myAnswer !== "not_yet")),
  );
  timed.sort((a, b) => (a.meetingStart as Date).getTime() - (b.meetingStart as Date).getTime());
  // A Did you meet? waiting to be answered comes before a reading still ahead.
  return timed.find((checkout) => checkout.step === "did_you_meet") ?? timed[0] ?? null;
}

function rank(checkout: Checkout): number {
  if (checkout.step === "closed" || checkout.status === "cancelled" || checkout.status === "unavailable")
    return 3;
  if (checkout.turn === "yours") return 0;
  if (checkout.turn === "theirs") return 1;
  return 2;
}

function byTurn(a: Checkout, b: Checkout): number {
  return rank(a) - rank(b);
}

function Cover({ checkout, designs }: { checkout: Checkout; designs: Map<string, string | null> }) {
  const book = shownBook(checkout);
  if (!book) return <span className="ix-nobook" />;
  const known = book.design !== undefined || designs.has(book.id);
  if (!known) return <span className="ix-nobook" />;
  const design = book.design !== undefined ? book.design : designs.get(book.id);
  const name = checkout.role === "author" && !checkout.readerBook ? "" : checkout.otherName;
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
  const [meeting, setMeeting] = useState<Meeting | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  useEffect(() => {
    api
      .GET("/meetings/{checkout_id}", { params: { path: { checkout_id: checkout.id } } })
      .then(({ data }) => setMeeting(data ?? null))
      .catch(() => undefined);
  }, [checkout.id]);
  const start = checkout.meetingStart as Date;
  const minutes = meeting?.minutes ?? 30;
  const until = new Date(start.getTime() + minutes * 60_000);
  const to = `/checkouts/${checkout.id}`;
  const where = meeting?.video_link ? linkWord(meeting.video_link) : meeting?.place_note;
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
          {meeting?.video_link ? (
            <a className="button button-secondary" href={meeting.video_link} target="_blank" rel="noreferrer">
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
            onClick={async () => setProblem(await downloadInvite(checkout.id))}
          >
            {CALENDAR}
            Add to my calendar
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
  const at = checkout.stepAt;
  switch (checkout.step) {
    case "answer":
      return at ? `Answer by ${shortDay(at)}` : "Answer";
    case "asked":
      return `You asked on ${shortDay(at ?? checkout.createdAt)}.`;
    case "share_times":
      return "Share when you're free";
    case "waiting_for_times":
      return "";
    case "pick_time":
      return "Pick a time";
    case "shared_times":
      return "You shared when you're free.";
    case "scheduled":
      return at ? dayAt(at) : "";
    case "did_you_meet":
      return checkout.myAnswer === "not_yet"
        ? "Pick a new time"
        : at
          ? `Answer by ${shortDay(at)}`
          : "Did you meet?";
    default:
      if (checkout.cancelledBy === "you") return "You cancelled.";
      if (checkout.cancelledBy === "them") return `${firstName(checkout.otherName)} cancelled.`;
      return "This book isn't available right now.";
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

/** Past meets: the other person's covers on the bay shelf, month names above the first of each month. */
export function PastShelf({ past, all = false }: { past: PastMeet[]; all?: boolean }) {
  return (
    <section className="pm" id="past-meets" aria-labelledby="past-meets-h">
      <div className="shelf-head pm-head">
        <h2 id="past-meets-h" className="pm-h">
          Past meets
        </h2>
        {all && <Link to="/checkouts/past-meets">Show all</Link>}
      </div>
      <PastRow past={past} />
    </section>
  );
}

export function PastRow({ past }: { past: PastMeet[] }) {
  let month = "";
  return (
    <div className="pm-row">
      <div className="pm-books">
        {past.map((meet) => {
          const met = parseApiDate(meet.met_on);
          const label = met.toLocaleDateString("en-US", { month: "long" });
          const first = label !== month;
          month = label;
          return (
            <Link key={meet.checkout_id} className="pm-book" to={`/checkouts/${meet.checkout_id}`}>
              <span className="pm-month" aria-hidden={!first || undefined}>
                {first ? label : ""}
              </span>
              {meet.other_book ? (
                <BookObject
                  id={meet.other_book.id}
                  design={meet.other_book.design}
                  book={{ title: meet.other_book.title, authorName: meet.other_name }}
                />
              ) : (
                <span className="pm-plain" />
              )}
              <b>{meet.other_name}</b>
              <span>{label}</span>
            </Link>
          );
        })}
      </div>
      <div className="ledge" />
    </div>
  );
}
