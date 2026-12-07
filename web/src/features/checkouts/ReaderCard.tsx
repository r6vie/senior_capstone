import { type ReactNode, useEffect, useId, useRef, useState } from "react";
import { api } from "../../api/client";
import { errorMessage, NO_CONNECTION } from "../../api/errors";
import { Button } from "../../ui/Button";

// The reader card is the note to the author (open browsing, docs/design/system.md Additions, approved by Josef
// 2026-12-06): one card per checkout, white with a 2px ink line; the caption and the member's name in its head; ruled
// serif lines written on directly; "Help me write it" in a sunk foot. The Librarian's help is one question inside the
// card, and it drafts the card only from the answer. A new checkout starts with an empty card, edited nowhere else.

export const MAX_CARD = 1000;
// The count shows from here, quietly, so the limit is never a surprise.
const COUNT_FROM = 900;

function Head({ caption, name }: { caption: string; name?: string }) {
  return (
    <div className="rc-head">
      <span className="rc-caption">{caption}</span>
      {name && <span className="rc-name">{name}</span>}
    </div>
  );
}

/** A card as it was sent: what the author reads, and what the reader sees once it's gone. */
export function ReaderCardView({
  text,
  name,
  caption = "Reader card",
}: {
  text: string;
  name?: string;
  caption?: string;
}) {
  return (
    <div className="rc">
      <Head caption={caption} name={name} />
      <p className="rc-lines rc-text">{text}</p>
    </div>
  );
}

function PenMark() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <path d="M15 4l5 5L9 20H4v-5L15 4z" />
    </svg>
  );
}

/** The card being written, for `bookId` by `authorFirst`. `seed`: the member's search words, when the checkout began
 *  from a search. */
export function ReaderCardEditor({
  bookId,
  authorFirst,
  name,
  value,
  onChange,
  seed,
  invalid,
  describedBy,
  onHelping,
  children,
}: {
  bookId: string;
  authorFirst: string;
  name: string;
  value: string;
  onChange: (value: string) => void;
  seed?: string;
  invalid?: boolean;
  describedBy?: string;
  /** The Librarian's question is open or drafting: the card can't be sent meanwhile. */
  onHelping?: (helping: boolean) => void;
  /** Under the lines, inside the card: the field's own error. */
  children?: ReactNode;
}) {
  const cardId = useId();
  const answerId = useId();
  const countId = useId();
  const [question, setQuestion] = useState<string | null>(null);
  const [answer, setAnswer] = useState("");
  const [busy, setBusy] = useState(false);
  const [drafting, setDrafting] = useState(false);
  // Once the Librarian has drafted it, the reader can ask again rather than only edit.
  const [drafted, setDrafted] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const answerField = useRef<HTMLTextAreaElement>(null);
  const cardField = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    onHelping?.(question !== null);
  }, [question, onHelping]);
  // The question opens with the keyboard in its answer.
  useEffect(() => {
    if (question !== null) answerField.current?.focus();
  }, [question]);

  async function ask() {
    setBusy(true);
    setProblem(null);
    const { data, error } = await api
      .POST("/checkouts/card/question", { body: { book_id: bookId } })
      .catch(() => ({ data: undefined, error: NO_CONNECTION }));
    setBusy(false);
    if (!data) return setProblem(errorMessage(error));
    setQuestion(data.question);
  }

  async function draft() {
    setBusy(true);
    setDrafting(true);
    setProblem(null);
    const { data, error } = await api
      .POST("/checkouts/card/draft", {
        body: { book_id: bookId, answer: answer.trim(), seed: seed || undefined },
      })
      .catch(() => ({ data: undefined, error: NO_CONNECTION }));
    setBusy(false);
    setDrafting(false);
    if (!data) return setProblem(errorMessage(error));
    onChange(data.card.slice(0, MAX_CARD));
    setDrafted(true);
    setQuestion(null);
    requestAnimationFrame(() => cardField.current?.focus());
  }

  const over = value.length > MAX_CARD;
  const counting = value.length >= COUNT_FROM;
  const helpFoot = !value.trim() || drafted;

  if (question !== null) {
    return (
      <div className="rc" aria-busy={busy || undefined}>
        <Head caption="Your reader card" name={name} />
        <div className="rc-ask">
          <label className="voice rc-question" htmlFor={answerId}>
            {question}
          </label>
          <textarea
            id={answerId}
            ref={answerField}
            className="rc-answer"
            value={answer}
            readOnly={drafting}
            maxLength={MAX_CARD}
            onChange={(event) => {
              setAnswer(event.target.value);
              setProblem(null);
            }}
          />
          {problem && (
            <p role="alert" className="message message-error">
              <span>!</span>
              <span>{problem}</span>
            </p>
          )}
        </div>
        <div className="rc-foot">
          <button
            type="button"
            className="rc-help"
            disabled={busy}
            onClick={() => {
              setQuestion(null);
              setProblem(null);
              requestAnimationFrame(() => cardField.current?.focus());
            }}
          >
            Write it myself
          </button>
          {/* While it writes it stays white and says so, rather than greying out as if it were dead. */}
          <Button
            variant="secondary"
            disabled={!drafting && (busy || !answer.trim())}
            aria-busy={drafting || undefined}
            onClick={() => !busy && draft()}
          >
            {/* Both labels hold the width, so the button doesn't jump as it starts writing. */}
            <span className="rc-swap">
              <span aria-hidden={drafting || undefined}>Write my card</span>
              <span aria-hidden={!drafting || undefined}>Writing…</span>
            </span>
          </Button>
        </div>
      </div>
    );
  }

  return (
    <div className="rc" data-invalid={invalid || undefined}>
      <Head caption="Your reader card" name={name} />
      <div className="rc-write">
        <textarea
          id={cardId}
          ref={cardField}
          className="rc-lines"
          value={value}
          aria-label={`Your note to ${authorFirst}`}
          aria-invalid={invalid || over || undefined}
          aria-describedby={[describedBy, counting ? countId : null].filter(Boolean).join(" ") || undefined}
          onChange={(event) => onChange(event.target.value)}
        />
        {!value && (
          <span className="rc-hint" aria-hidden="true">
            Your note to <b>{authorFirst}</b>. Who you are, and what you're trying to figure out.
          </span>
        )}
      </div>
      {children}
      {(helpFoot || counting) && (
        <div className="rc-foot">
          {helpFoot && (
            <button
              type="button"
              className="rc-help"
              disabled={busy}
              aria-busy={busy || undefined}
              onClick={ask}
            >
              <PenMark />
              {drafted ? "Ask me again" : "Help me write it"}
            </button>
          )}
          {counting && (
            <span id={countId} className="rc-count" data-over={over || undefined}>
              {over && "Too long · "}
              {value.length} / {MAX_CARD}
            </span>
          )}
          {problem && (
            <p role="alert" className="message message-error">
              <span>!</span>
              <span>{problem}</span>
            </p>
          )}
        </div>
      )}
    </div>
  );
}
