import {
  type FormEvent,
  type KeyboardEvent,
  useCallback,
  useEffect,
  useId,
  useLayoutEffect,
  useRef,
  useState,
} from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../../api/client";
import { errorMessage } from "../../api/errors";
import type { components } from "../../api/schema";
import { ArtImage } from "../../ui/art/ArtImage";
import { artFor, coverInk } from "../../ui/art/bookArt";
import { Button } from "../../ui/Button";
import { PageLoading } from "../../ui/Loading";
import "./MessagesPage.css";
import { usePageTitle } from "../../ui/usePageTitle";
import { loadBook, loadedBook } from "../discovery/bookPreload";

// The conversation inside an accepted checkout (plan item C3, docs/trove.md §6, §9.8), as a chat
// (docs/design/system.md, "Trove on a phone" and "Desktop, from the phone redesign"): it opens at the newest message,
// yours on the right and theirs on the left, with the composer pinned to the foot. On a wide screen the book and the
// meeting sit in a sunk rail beside it. Small on purpose: no live updates, read receipts or typing indicators. The
// page checks for new messages every so often while it's open, and tells the API only what it has actually shown.

type Thread = components["schemas"]["Thread"];
type Message = components["schemas"]["Message"];
type Reading = components["schemas"]["ReadingCheckout"];
type Lending = components["schemas"]["LendingCheckout"];

const MAX_MESSAGE = 2000;
const CHECK_EVERY_MS = 20_000;
// Messages from one person this close together are one run, with one time under it.
const RUN_MS = 10 * 60_000;
// Close enough to the foot to count as reading the newest, so a new message keeps the thread at its foot.
const AT_FOOT_PX = 80;

const dayFormat = new Intl.DateTimeFormat(undefined, { weekday: "short", month: "short", day: "numeric" });
const timeFormat = new Intl.DateTimeFormat(undefined, { hour: "numeric", minute: "2-digit" });
const meetingFormat = new Intl.DateTimeFormat(undefined, { weekday: "long", month: "short", day: "numeric" });
const dayOf = (iso: string) => dayFormat.format(new Date(iso));
const timeOf = (iso: string) => timeFormat.format(new Date(iso));

/** The book and the meeting, for the rail: from the member's checkouts, since the thread doesn't carry them. */
type Rail = { bookId: string; title: string; author: string | null; meeting: string | null };

function useRail(checkoutId: string): Rail | null {
  const [rail, setRail] = useState<Rail | null>(null);
  useEffect(() => {
    let stale = false;
    api
      .GET("/checkouts")
      .then(({ data }) => {
        if (stale || !data) return;
        const reading = data.reading?.find((item: Reading) => item.id === checkoutId);
        const lending = data.lending?.find((item: Lending) => item.id === checkoutId);
        const item = reading ?? lending;
        if (!item) return;
        setRail({
          bookId: item.book_id,
          title: item.book_title,
          // Lending, the book is the member's own.
          author: reading ? reading.author_name : null,
          meeting: item.meeting_start ?? null,
        });
      })
      // The rail is a convenience; the conversation stands without it.
      .catch(() => undefined);
    return () => {
      stale = true;
    };
  }, [checkoutId]);
  return rail;
}

function RailCover({ bookId }: { bookId: string }) {
  const [design, setDesign] = useState(() => loadedBook(bookId)?.design);
  useEffect(() => {
    let stale = false;
    loadBook(bookId)
      .then(({ data }) => {
        if (!stale && data) setDesign(data.design);
      })
      .catch(() => undefined);
    return () => {
      stale = true;
    };
  }, [bookId]);
  const art = artFor(bookId, design);
  return (
    <span className="book chat-rail-book" aria-hidden="true">
      <span className="book-cover" style={coverInk(art)}>
        <ArtImage className="book-art" src={art.cover} />
      </span>
    </span>
  );
}

/** A run: one person's messages close together, or one note from the app. */
type Run = { day: string | null; mine: boolean; note: boolean; items: Message[] };

function runsOf(messages: Message[]): Run[] {
  const runs: Run[] = [];
  let lastDay: string | null = null;
  for (const message of messages) {
    const day = dayOf(message.sent_at);
    const newDay = day !== lastDay;
    lastDay = day;
    const last = runs.at(-1);
    const previous = last?.items.at(-1);
    const joins =
      last &&
      previous &&
      !newDay &&
      !last.note &&
      message.kind !== "note" &&
      last.mine === message.from_me &&
      new Date(message.sent_at).getTime() - new Date(previous.sent_at).getTime() < RUN_MS;
    if (joins) last.items.push(message);
    else
      runs.push({
        day: newDay ? day : null,
        mine: message.from_me,
        note: message.kind === "note",
        items: [message],
      });
  }
  return runs;
}

function RunItems({ run, otherName }: { run: Run; otherName: string }) {
  const newest = run.items.at(-1) as Message;
  if (run.note) {
    // From the app, such as a confirmed meeting time: a plain line, not someone's words.
    return (
      <li className="chat-note">
        <span>{newest.text}</span> <time dateTime={newest.sent_at}>{timeOf(newest.sent_at)}</time>
      </li>
    );
  }
  const who = run.mine ? "You" : newest.sender_name || otherName;
  return (
    <li className={run.mine ? "chat-run chat-mine" : "chat-run"}>
      {run.items.map((message) => (
        <div key={message.id} className="chat-said">
          {message.kind === "checkout_note" && <span className="chat-label">{who}, checking out</span>}
          <p className="chat-bubble">
            <span className="iv-visually-hidden">{who}: </span>
            {message.text}
          </p>
        </div>
      ))}
      <time className="chat-time" dateTime={newest.sent_at}>
        {timeOf(newest.sent_at)}
      </time>
    </li>
  );
}

/** The visible screen, which on a phone shrinks as the keyboard comes up: the chat keeps to it, so the composer
 *  rides on the keyboard and the newest message sits just above it. The page exists only once the thread has
 *  loaded (`shown`), so the hook attaches then. */
function useKeyboardFit(target: React.RefObject<HTMLElement | null>, shown: boolean, onChange: () => void) {
  const changed = useRef(onChange);
  changed.current = onChange;
  // biome-ignore lint/correctness/useExhaustiveDependencies: attaches again once the page is shown
  useEffect(() => {
    const view = window.visualViewport;
    const box = target.current;
    if (!view || !box) return;
    const follow = () => {
      box.style.setProperty("--view-h", `${view.height}px`);
      box.style.setProperty("--view-top", `${view.offsetTop}px`);
      changed.current();
    };
    follow();
    view.addEventListener("resize", follow);
    view.addEventListener("scroll", follow);
    return () => {
      view.removeEventListener("resize", follow);
      view.removeEventListener("scroll", follow);
    };
  }, [target, shown]);
}

export function MessagesPage() {
  const { checkoutId = "" } = useParams();
  const [thread, setThread] = useState<Thread | null>(null);
  usePageTitle(thread ? `Messages with ${thread.other_name}` : "Messages");
  const rail = useRail(checkoutId);
  const [missing, setMissing] = useState(false);
  // A failed check (the server restarting, a dropped connection) never hides a conversation already shown.
  const [loadFailed, setLoadFailed] = useState(false);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const textId = useId();
  const hintId = useId();
  // Only the newest load may update the page; an older, slower answer must not replace a newer one.
  const latest = useRef(0);
  // The newest message already reported as seen, so a check every 20 seconds doesn't repeat itself.
  const reported = useRef<string | null>(null);
  // A second click or Enter before the first send answers must not post the message twice.
  const sending = useRef(false);
  const page = useRef<HTMLElement>(null);
  const scroller = useRef<HTMLDivElement>(null);
  const box = useRef<HTMLTextAreaElement>(null);
  // Whether the thread is at its foot, so new messages keep it there; scrolled up to read, it stays put.
  const atFoot = useRef(true);

  const toFoot = useCallback(() => {
    const list = scroller.current;
    if (list && atFoot.current) list.scrollTop = list.scrollHeight;
  }, []);
  useKeyboardFit(page, Boolean(thread), toFoot);

  const load = useCallback(async () => {
    const request = ++latest.current;
    let data: Thread | undefined;
    let notFound = false;
    try {
      const result = await api.GET("/messages/{checkout_id}", {
        params: { path: { checkout_id: checkoutId } },
      });
      data = result.data;
      notFound = result.response.status === 404;
    } catch {
      // A dropped connection: treated like any other failed check below.
    }
    if (request !== latest.current) return;
    if (!data) {
      // Only a real "not found" means there is no conversation; anything else is worth another try.
      if (notFound) setMissing(true);
      else setLoadFailed(true);
      return;
    }
    setLoadFailed(false);
    setThread(data);
    const newest = data.messages.at(-1)?.sent_at;
    // Only what is on screen counts as read, and only while someone can see the page.
    if (newest && newest !== reported.current && document.visibilityState === "visible") {
      try {
        const { response } = await api.POST("/messages/{checkout_id}/read", {
          params: { path: { checkout_id: checkoutId } },
          body: { seen_up_to: newest },
        });
        // Remembered only once it worked, so a failed attempt is tried again on the next check.
        if (response.ok) reported.current = newest;
      } catch {
        // Tried again on the next check.
      }
    }
  }, [checkoutId]);

  useEffect(() => {
    load();
    const timer = window.setInterval(() => {
      if (document.visibilityState === "visible") load();
    }, CHECK_EVERY_MS);
    const onVisible = () => {
      if (document.visibilityState === "visible") load();
    };
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", onVisible);
      latest.current += 1;
    };
  }, [load]);

  // It opens at the newest message, and stays at the foot as messages come in while it's there.
  const count = thread?.messages.length ?? 0;
  // biome-ignore lint/correctness/useExhaustiveDependencies: runs as messages arrive
  useLayoutEffect(() => {
    toFoot();
  }, [count, toFoot]);

  // The composer grows with what's written, up to a few lines, and then scrolls inside itself.
  // biome-ignore lint/correctness/useExhaustiveDependencies: measures again for each change of text
  useLayoutEffect(() => {
    const field = box.current;
    if (!field) return;
    field.style.height = "auto";
    field.style.height = `${field.scrollHeight + field.offsetHeight - field.clientHeight}px`;
    toFoot();
  }, [text, toFoot]);

  async function send(event?: FormEvent) {
    event?.preventDefault();
    if (sending.current) return;
    if (!text.trim()) return setError("Write something first.");
    sending.current = true;
    setBusy(true);
    setError(null);
    let failure: unknown = null;
    try {
      ({ error: failure } = await api.POST("/messages/{checkout_id}", {
        params: { path: { checkout_id: checkoutId } },
        body: { text: text.trim() },
      }));
    } catch {
      failure = { detail: "We couldn't send that. Check your connection and try again." };
    }
    sending.current = false;
    setBusy(false);
    if (failure) return setError(errorMessage(failure));
    setText("");
    atFoot.current = true;
    // Reload rather than add it by hand, so anything the other person sent meanwhile shows too.
    await load();
  }

  // With a mouse and keyboard, Enter sends and Shift+Enter starts a new line; on a phone, return is a new line.
  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) return;
    if (!window.matchMedia?.("(hover: hover) and (pointer: fine)").matches) return;
    event.preventDefault();
    send();
  }

  if (missing) {
    return (
      <main className="shell-page messages-page">
        <h1 className="page-title">Messages</h1>
        <div className="empty">
          <h3>This conversation isn't available.</h3>
          <p>
            A conversation opens once the author says yes. <Link to="/checkouts">Back to Checkouts</Link>
          </p>
        </div>
      </main>
    );
  }

  if (!thread && loadFailed) {
    return (
      <main className="shell-page messages-page">
        <h1 className="page-title">Messages</h1>
        <p role="alert" className="message message-error">
          <span>!</span>
          <span>
            We couldn't load this conversation.{" "}
            <Button variant="quiet" onClick={() => load()}>
              Try again
            </Button>
          </span>
        </p>
      </main>
    );
  }

  if (!thread) {
    return (
      <main className="shell-page messages-page" aria-busy="true">
        <PageLoading />
      </main>
    );
  }

  const meetingAt = rail?.meeting ? new Date(rail.meeting) : null;

  return (
    <main className="chat-page" ref={page}>
      <aside className="chat-rail" aria-label="The checkout">
        <Link className="chat-rail-back" to="/checkouts">
          <span aria-hidden="true">←</span>Checkouts
        </Link>
        {rail && (
          <>
            <div className="chat-rail-row">
              <RailCover bookId={rail.bookId} />
              <div>
                <span className="chat-rail-key">{rail.author ? "Checking out" : "Your book"}</span>
                <span className="chat-rail-title">{rail.title}</span>
                {rail.author && <span className="chat-rail-by">by {rail.author}</span>}
              </div>
            </div>
            <div className="chat-rail-meeting">
              <span className="chat-rail-key">Meeting</span>
              {meetingAt && (
                <span className="chat-rail-when">
                  {meetingFormat.format(meetingAt)}
                  <br />
                  {timeFormat.format(meetingAt)}
                </span>
              )}
              <Link className="chat-rail-link" to={`/checkouts/${checkoutId}/meeting`}>
                {meetingAt ? "Change time" : "Arrange the reading"}
              </Link>
            </div>
          </>
        )}
      </aside>
      <section className="chat">
        <header className="chat-head">
          <Link className="chat-back" to="/checkouts" aria-label="Back to Checkouts">
            <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true">
              <path d="M15 5l-7 7 7 7" />
            </svg>
          </Link>
          <span className="chat-initial" aria-hidden="true">
            {thread.other_name.charAt(0)}
          </span>
          <div className="chat-who">
            <h1 aria-label={`Messages with ${thread.other_name}`}>{thread.other_name}</h1>
            <span className="chat-book">{thread.book_title}</span>
          </div>
        </header>
        <div
          className="chat-scroll"
          ref={scroller}
          onScroll={(event) => {
            const list = event.currentTarget;
            atFoot.current = list.scrollHeight - list.scrollTop - list.clientHeight < AT_FOOT_PX;
          }}
        >
          <div className="chat-column">
            {loadFailed && (
              <p role="status" className="chat-status">
                Couldn't check for new messages just now. We'll keep trying.
              </p>
            )}
            <ol className="chat-thread" aria-label={`Conversation with ${thread.other_name}`}>
              {runsOf(thread.messages).flatMap((run) => {
                const first = run.items[0] as Message;
                const items = [<RunItems key={first.id} run={run} otherName={thread.other_name} />];
                if (run.day)
                  items.unshift(
                    <li key={`day-${first.id}`} className="chat-day">
                      <span>{run.day}</span>
                    </li>,
                  );
                return items;
              })}
            </ol>
          </div>
        </div>
        <div className="chat-bar">
          {thread.can_write ? (
            <form onSubmit={send} className="chat-compose">
              {error && (
                <p id={hintId} className="message message-error chat-problem" role="alert">
                  <span>!</span>
                  <span>{error}</span>
                </p>
              )}
              <label htmlFor={textId} className="iv-visually-hidden">
                Write to {thread.other_name}
              </label>
              <textarea
                ref={box}
                id={textId}
                className="chat-field"
                rows={1}
                value={text}
                placeholder="Write a message"
                maxLength={MAX_MESSAGE}
                aria-invalid={error ? true : undefined}
                aria-describedby={error ? hintId : undefined}
                onKeyDown={onKeyDown}
                onFocus={() => {
                  atFoot.current = true;
                }}
                onChange={(event) => {
                  setText(event.target.value);
                  setError(null);
                }}
              />
              <Button type="submit" className="chat-send" disabled={busy} aria-busy={busy}>
                Send
              </Button>
            </form>
          ) : (
            <p className="chat-closed">This conversation is closed. You can still read it.</p>
          )}
        </div>
      </section>
    </main>
  );
}
