import { useCallback, useEffect, useId, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import { errorMessage, isAway, NO_CONNECTION, retryAfterMs } from "../../api/errors";
import { useWhenBack } from "../../api/status";
import type { ExpressionName } from "../../ui/rig";
import { LibrarianRig } from "../../ui/rig";

// Starting a checkout (board CheckoutStart, S1–S8, and F7 on Check out again): the Librarian drops in, writes a start
// from the author's chapters (the reader's own book and, on a later checkout, their last talk) and the reader makes it
// their own. Sending creates the checkout; nothing reaches the author before that.

/** A start that hasn't come in this long is given up on (S1). */
export const START_WAIT_MS = 15_000;
export const MAX_NOTE = 1000;
/** The entrance's drop, landing and blink (the rig's "enter"); a start that comes sooner waits to be noted. */
const LANDED_MS = 3600;
/** How fast the start writes itself into the box (S2), a few words at a time. */
const WORDS_EVERY_MS = 70;

type Phase = "writing" | "ready" | "failed" | "own";
export type Blocked = "too_many" | "unavailable";

/** Which S state a 409 is: the API says it in words. */
function refusal(text: string): Blocked | null {
  if (/three checkouts open/i.test(text)) return "too_many";
  if (/isn[’']t available|can[’']t be checked out/i.test(text)) return "unavailable";
  return null;
}

function prefersReducedMotion(): boolean {
  return Boolean(window.matchMedia?.("(prefers-reduced-motion: reduce)").matches);
}

export function Start({
  bookId,
  authorName,
  narrow,
  onSent,
  onBlocked,
}: {
  bookId: string;
  authorName: string;
  narrow: boolean;
  /** The new checkout's id. */
  onSent: (checkoutId: string) => void;
  onBlocked: (kind: Blocked) => void;
}) {
  const name = authorName.trim().split(/\s+/)[0] ?? authorName;
  const [phase, setPhase] = useState<Phase>("writing");
  const [note, setNote] = useState("");
  const [said, setSaid] = useState("");
  const [edited, setEdited] = useState(false);
  const [shown, setShown] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const [expression, setExpression] = useState<ExpressionName>("enter");
  // The Librarian is away (a 503 ai_unavailable): the spectacles doze and the start isn't offered again until
  // GET /status says it's back (ErrorPages' away language). `firstMs` is the 503's Retry-After.
  const [away, setAway] = useState<{ firstMs: number | null } | null>(null);
  const [back, setBack] = useState(false);
  const asked = useRef(0);
  const typing = useRef(0);
  const opened = useRef(Date.now());
  const box = useRef<HTMLTextAreaElement>(null);
  const titleId = useId();

  const stopTyping = useCallback(() => window.clearInterval(typing.current), []);

  /** The start writes itself into the box a word or two at a time; reduced motion puts it there at once. */
  const typeIn = useCallback(
    (text: string) => {
      stopTyping();
      if (prefersReducedMotion()) return setNote(text);
      const words = text.split(/(?<=\s)/);
      let count = 0;
      setNote("");
      typing.current = window.setInterval(() => {
        count = Math.min(words.length, count + 2);
        setNote(words.slice(0, count).join(""));
        if (count >= words.length) window.clearInterval(typing.current);
      }, WORDS_EVERY_MS);
    },
    [stopTyping],
  );

  const ask = useCallback(
    async (avoid: string[]) => {
      const mine = ++asked.current;
      stopTyping();
      setPhase("writing");
      setEdited(false);
      setExpression((was) => (was === "enter" ? "enter" : "write"));
      setProblem(null);
      setAway(null);
      setBack(false);
      const giveUp = () => {
        setPhase("failed");
        setNote("");
        setExpression("listen");
      };
      const timer = window.setTimeout(() => {
        if (mine !== asked.current) return;
        asked.current++;
        giveUp();
      }, START_WAIT_MS);
      try {
        // `avoid` comes with josef/start-note-evals (asking again); the first ask doesn't need it.
        const body = avoid.length ? { book_id: bookId, avoid: avoid.slice(-3) } : { book_id: bookId };
        const { data, error, response } = await api.POST("/checkouts/start-note", { body });
        if (mine !== asked.current) return;
        window.clearTimeout(timer);
        // Refused before anything is written: three open, or not available (S5, S6).
        if (response.status === 409) {
          const blocked = refusal(errorMessage(error));
          if (blocked) return onBlocked(blocked);
        }
        if (!data && response.status === 503 && isAway(error)) {
          giveUp();
          setExpression("rest");
          return setAway({ firstMs: retryAfterMs(response) });
        }
        if (!data) return giveUp();
        setSaid(
          data.from_last_time
            ? `I’ve started one from your last talk and ${name}’s chapters.`
            : data.chapter_title
              ? `I’ve started one from ${name}’s chapter “${data.chapter_title}”. Make it yours.`
              : "I’ve started one. Make it yours.",
        );
        setShown([...avoid, data.note]);
        setPhase("ready");
        typeIn(data.note);
        // Noted once as it arrives, but never before the spectacles have landed.
        const wait = Math.max(0, LANDED_MS - (Date.now() - opened.current));
        window.setTimeout(() => {
          if (mine === asked.current) setExpression("nod");
        }, wait);
      } catch {
        if (mine !== asked.current) return;
        window.clearTimeout(timer);
        giveUp();
      }
    },
    [bookId, name, onBlocked, stopTyping, typeIn],
  );

  // biome-ignore lint/correctness/useExhaustiveDependencies: one start when the page opens
  useEffect(() => {
    void ask([]);
    return () => {
      asked.current++;
      stopTyping();
    };
  }, []);

  // Back: the spectacles wake, and the start can be asked for again. It isn't written on its own.
  useWhenBack(
    Boolean(away) && !back,
    () => {
      setBack(true);
      setExpression("wake");
    },
    away?.firstMs ?? null,
  );
  const dozing = Boolean(away) && !back;

  function writeOwn() {
    asked.current++;
    stopTyping();
    setPhase("own");
    setNote("");
    setExpression("listen");
    requestAnimationFrame(() => box.current?.focus());
  }

  async function send() {
    const card = note.trim();
    if (!card || card.length > MAX_NOTE) return;
    setBusy(true);
    setProblem(null);
    try {
      const { data, error, response } = await api.POST("/checkouts", { body: { book_id: bookId, card } });
      setBusy(false);
      if (data) return onSent(data.id);
      const text = errorMessage(error);
      const blocked = response.status === 409 ? refusal(text) : null;
      if (blocked) return onBlocked(blocked);
      setProblem(text);
    } catch {
      setBusy(false);
      setProblem(errorMessage(NO_CONNECTION));
    }
  }

  const sub =
    phase === "writing"
      ? `Writing you a start from ${name}’s chapters`
      : phase === "ready"
        ? said
        : phase === "failed" && !away
          ? "I couldn’t write a start just now."
          : null;
  // S3: once the note is the reader's own, the Librarian can be asked again, quietly.
  const askAgain = (phase === "own" || phase === "failed" || edited) && !dozing;

  return (
    <section className="st" aria-labelledby={titleId}>
      <div className="st-who">
        <span className="st-mark">
          <LibrarianRig
            expression={expression}
            then={phase === "writing" ? "write" : "listen"}
            label="The Librarian"
            floor
            loop={dozing}
          />
        </span>
        <p className="st-name">The Librarian</p>
        <h2 id={titleId} className="st-say">
          Tell {name} what you’d like to learn.
        </h2>
      </div>
      <ol className="st-path">
        <li className="st-step" data-on="true">
          <span className="st-node">1</span>
          <div className="st-body">
            <p className="st-h">Your note</p>
            <p className="st-sub" role="status">
              {dozing && (
                <span className="st-dozing">
                  <LibrarianRig expression="rest" label="The Librarian is away" loop />
                </span>
              )}
              {sub}
              {phase === "writing" && (
                <span className="st-dots" aria-hidden="true">
                  <i />
                  <i />
                  <i />
                </span>
              )}
            </p>
            <div className="st-box">
              {phase === "writing" ? (
                <div className="st-lines" aria-hidden="true">
                  <i />
                  <i />
                  <i />
                </div>
              ) : (
                <textarea
                  ref={box}
                  className="st-in"
                  rows={narrow ? 6 : 4}
                  value={note}
                  maxLength={MAX_NOTE}
                  aria-label={`Your note to ${name}`}
                  placeholder={`Write to ${name}`}
                  onChange={(event) => {
                    stopTyping();
                    setNote(event.target.value);
                    if (phase === "ready") setEdited(true);
                    else if (phase === "failed") setPhase("own");
                  }}
                />
              )}
              <div className="st-foot">
                {phase === "writing" && (
                  <button type="button" className="button button-quiet" onClick={writeOwn}>
                    Write my own
                  </button>
                )}
                {askAgain && (
                  <button type="button" className="st-again" onClick={() => void ask(shown)}>
                    Ask the Librarian for a start
                  </button>
                )}
                <button
                  type="button"
                  className="button button-primary"
                  disabled={phase === "writing" || !note.trim() || busy}
                  aria-busy={busy || undefined}
                  onClick={send}
                >
                  Ask to check out
                </button>
              </div>
            </div>
            {problem && (
              <p role="alert" className="cd-err">
                {problem}
              </p>
            )}
          </div>
        </li>
        <li className="st-step">
          <span className="st-node">2</span>
          <div className="st-body">
            <p className="st-h">{name} says yes</p>
            <p className="st-sub">{name} answers here, in this conversation.</p>
          </div>
        </li>
        <li className="st-step">
          <span className="st-node">3</span>
          <div className="st-body">
            <p className="st-h">You pick half an hour</p>
            <p className="st-sub">Inside the times {name} is free, then you talk.</p>
          </div>
        </li>
      </ol>
    </section>
  );
}

/** S5, S6: the Librarian says why there's no checkout to start. Centred where the start would be, no frame. */
export function BlockedStart({ kind, name, page = false }: { kind: Blocked; name: string; page?: boolean }) {
  const first = name.trim().split(/\s+/)[0] ?? name;
  const Heading = page ? "h1" : "h2";
  return (
    <div className={page ? "shell-page st-blocked" : "st-blocked"}>
      <span className="st-mark">
        <LibrarianRig expression={kind === "too_many" ? "curious" : "away"} label="The Librarian" floor />
      </span>
      <p className="st-name">The Librarian</p>
      {kind === "too_many" ? (
        <>
          <Heading className="st-say">You have three checkouts open.</Heading>
          <p className="st-why">When one of them ends, {first}’s book will be here.</p>
          <Link className="button button-secondary" to="/checkouts">
            See my checkouts
          </Link>
        </>
      ) : (
        <>
          <Heading className="st-say">This book isn’t available right now.</Heading>
          <Link className="button button-secondary" to="/">
            Back to the shelf
          </Link>
        </>
      )}
    </div>
  );
}
