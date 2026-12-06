import { type ReactNode, useId, useState } from "react";
import { api } from "../../api/client";
import { errorMessage, NO_CONNECTION } from "../../api/errors";
import { Button } from "../../ui/Button";

// The reader card is the note to the author (open browsing, docs/design/system.md Additions, approved by Josef
// 2026-12-06): one card per checkout, white with a 2px ink line; the caption and the member's name in its head; ruled
// serif lines written on directly; "Help me write it" in a sunk foot. The Librarian's help is one question inside the
// card, and it drafts the card only from the answer. A new checkout starts with an empty card, edited nowhere else.

export const MAX_CARD = 1000;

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
  /** Under the lines, inside the card: the field's own error. */
  children?: ReactNode;
}) {
  const cardId = useId();
  const answerId = useId();
  const [question, setQuestion] = useState<string | null>(null);
  const [answer, setAnswer] = useState("");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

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
    setProblem(null);
    const { data, error } = await api
      .POST("/checkouts/card/draft", {
        body: { book_id: bookId, answer: answer.trim(), seed: seed || undefined },
      })
      .catch(() => ({ data: undefined, error: NO_CONNECTION }));
    setBusy(false);
    if (!data) return setProblem(errorMessage(error));
    onChange(data.card.slice(0, MAX_CARD));
    setQuestion(null);
    setAnswer("");
  }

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
            className="rc-answer"
            value={answer}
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
          <Button
            variant="quiet"
            disabled={busy}
            onClick={() => {
              setQuestion(null);
              setProblem(null);
            }}
          >
            Write it myself
          </Button>
          <Button
            variant="secondary"
            disabled={busy || !answer.trim()}
            aria-busy={busy || undefined}
            onClick={draft}
          >
            Write my card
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
          className="rc-lines"
          value={value}
          maxLength={MAX_CARD}
          aria-label={`Your note to ${authorFirst}`}
          aria-invalid={invalid || undefined}
          aria-describedby={describedBy}
          onChange={(event) => onChange(event.target.value)}
        />
        {!value && (
          <span className="rc-hint" aria-hidden="true">
            Your note to <b>{authorFirst}</b>. Who you are, and what you're trying to figure out.
          </span>
        )}
      </div>
      {children}
      {!value.trim() && (
        <div className="rc-foot">
          <button
            type="button"
            className="rc-help"
            disabled={busy}
            aria-busy={busy || undefined}
            onClick={ask}
          >
            <PenMark />
            Help me write it
          </button>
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
