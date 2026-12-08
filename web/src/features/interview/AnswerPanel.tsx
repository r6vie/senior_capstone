import { type ReactNode, useEffect, useId, useRef, useState } from "react";
import { Button } from "../../ui/Button";
import { type LibrarianContext, LibrarianField, type LibrarianFieldHandle } from "./librarian/LibrarianField";
import { speechSupported, useSpeech } from "./useSpeech";

// The member's answer to one question: typed, or spoken and then corrected before sending.
// Drafts are kept in localStorage per question, so leaving mid-answer loses nothing.

type Mode = "typing" | "recording" | "transcript";

// The API's limit on one answer. A long dictation can pass it, and it's likely the member's best one.
export const MAX_ANSWER_LENGTH = 5000;

function MicIcon() {
  return (
    <svg
      width="18"
      height="18"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2.2"
      strokeLinecap="round"
      aria-hidden="true"
    >
      <rect x="9" y="3" width="6" height="11" rx="3" />
      <path d="M5 11a7 7 0 0 0 14 0M12 18v3" />
    </svg>
  );
}

function withSpeech(prior: string, heard: string): string {
  return prior ? `${prior}\n\n${heard}` : heard;
}

/** The way out of the questions. It never drops words: anything in the field goes with it. */
export interface AnswerExit {
  label: string;
  labelWithWords: string;
  onFinish: (words: string | undefined) => void;
  /** Pressed and on its way: the button holds its width and shows the busy dots. */
  busy?: boolean;
  /** Why the last press didn't go through, shown under the answer. */
  problem?: ReactNode;
}

interface Props {
  /** Give the panel this as its `key` too: one panel per question, each with its own draft. */
  draftKey: string;
  busy: boolean;
  onSend: (text: string) => void;
  /** Move past the question. Offered only while the field is empty. */
  onSkip?: () => void;
  /** Sits under the field, for what the member should know before answering. */
  note?: ReactNode;
  /** A quiet action beside Speak that's always there, in place of Skip. */
  aside?: ReactNode;
  exit?: AnswerExit;
  /** The Librarian reads this answer as it's typed, and marks it. */
  librarian?: LibrarianContext;
}

export function AnswerPanel({ draftKey, busy, onSend, onSkip, note, aside, exit, librarian }: Props) {
  const [mode, setMode] = useState<Mode>("typing");
  const [text, setText] = useState(() => readDraft(draftKey));
  const [draftSaved, setDraftSaved] = useState(false);
  const [micStopped, setMicStopped] = useState(false);
  const speech = useSpeech();
  const canSpeak = speechSupported();
  const fieldId = useId();
  const field = useRef<HTMLTextAreaElement>(null);
  const marked = useRef<LibrarianFieldHandle>(null);
  const labelId = useId();
  const focusField = () => (librarian ? marked.current?.focus() : field.current?.focus());
  const stopButton = useRef<HTMLButtonElement>(null);
  const previousMode = useRef<Mode>(mode);
  // What was in the field when Speak was pressed, and what the last recording added to it.
  const prior = useRef("");
  const lastHeard = useRef("");

  // Save the draft quietly a moment after the member stops typing.
  useEffect(() => {
    setDraftSaved(false);
    const timer = setTimeout(() => {
      writeDraft(draftKey, text);
      setDraftSaved(text.trim().length > 0);
    }, 600);
    return () => clearTimeout(timer);
  }, [draftKey, text]);

  // Dictated words count as typed: leaving or refreshing mid-recording mustn't lose them.
  useEffect(() => {
    const heard = speech.transcript.trim();
    if (mode === "recording" && heard) writeDraft(draftKey, withSpeech(prior.current, heard));
  }, [mode, speech.transcript, draftKey]);

  // Final results can arrive just after Stop, so bring the words in once listening has really ended.
  // The field only ever gains words here: an empty recording leaves what the member typed alone.
  useEffect(() => {
    if (mode !== "recording" || speech.listening) return;
    const heard = speech.transcript.trim();
    lastHeard.current = heard;
    setText(heard ? withSpeech(prior.current, heard) : prior.current);
    setMicStopped(speech.dropped);
    setMode(heard ? "transcript" : "typing");
  }, [mode, speech.listening, speech.transcript, speech.dropped]);

  // Speak, Stop and Cancel unmount as the mode changes; keep keyboard focus where the member is working.
  // biome-ignore lint/correctness/useExhaustiveDependencies: only a change of mode moves focus
  useEffect(() => {
    if (previousMode.current === mode) return;
    previousMode.current = mode;
    if (mode === "recording") stopButton.current?.focus();
    else focusField();
  }, [mode]);

  function record() {
    // "Record again" replaces only the last recording, unless the member has since edited it.
    const again = mode === "transcript" && lastHeard.current && text.endsWith(lastHeard.current);
    prior.current = again ? text.slice(0, -lastHeard.current.length).trimEnd() : text.trimEnd();
    setMicStopped(false);
    speech.start();
    setMode("recording");
  }

  function cancel() {
    speech.cancel();
    // Back to what was typed before: what was heard so far was only ever a draft of this recording.
    writeDraft(draftKey, text);
    setMode("typing");
  }

  // Typing answers what the microphone said: its line goes on the first keystroke (QC 2026-12-07).
  function type(next: string) {
    setText(next);
    if (speech.error) speech.clearError();
    if (micStopped && mode === "typing") setMicStopped(false);
  }

  const tooLong = text.length > MAX_ANSWER_LENGTH;
  const empty = !text.trim();

  function send() {
    if (tooLong) return;
    if (empty) {
      focusField();
      return;
    }
    // The Librarian has something to say before these words go: the field stays, and the next Send sends.
    if (marked.current?.holdSend(text)) return;
    onSend(text.trim());
  }

  // The Librarian's box: listening happens inside it, Cancel and Stop in its foot where Type and Send were, so the foot
  // doesn't move and no words sit on the floor below (UI Design, 2026-12-07). The ring and the words arriving say it's
  // listening; only a screen reader is told.
  if (mode === "recording" && librarian) {
    return (
      <div className="surf lib-card">
        <p className="lib-card-lab" aria-hidden="true">
          Your answer
        </p>
        <div className="iv-rec lib-rec">
          <div className="iv-ring">
            <b>
              <MicIcon />
            </b>
          </div>
          {speech.transcript && <p className="iv-live">{speech.transcript}</p>}
          <p className="iv-visually-hidden" role="status">
            Listening
          </p>
        </div>
        <div className="iv-row lib-afoot">
          <button type="button" className="button button-quiet" onClick={cancel}>
            Cancel
          </button>
          <span className="iv-grow" />
          <button
            type="button"
            ref={stopButton}
            className="button button-primary"
            onClick={() => speech.stop()}
          >
            Stop
          </button>
        </div>
      </div>
    );
  }

  if (mode === "recording") {
    return (
      <>
        <div className="panel iv-rec">
          <div className="iv-ring">
            <b>
              <MicIcon />
            </b>
          </div>
          {/* The words appearing are the honest sign that the microphone is working. */}
          {speech.transcript && <p className="iv-live">{speech.transcript}</p>}
          <p className="iv-note" role="status">
            Listening. Speak naturally. You can fix the words before anything is sent.
          </p>
        </div>
        <div className="iv-row">
          <button
            type="button"
            ref={stopButton}
            className="button button-primary"
            onClick={() => speech.stop()}
          >
            Stop
          </button>
          <span className="iv-grow" />
          <button type="button" className="button button-quiet" onClick={cancel}>
            Cancel
          </button>
        </div>
      </>
    );
  }

  const fieldBlock = (
    <>
      <div
        className={`field iv-answer${mode === "transcript" ? " iv-answer-edit" : ""}${librarian ? " lib-answer" : ""}`}
        data-invalid={tooLong || undefined}
      >
        <label htmlFor={fieldId} id={labelId} className="iv-visually-hidden">
          Your answer
        </label>
        {librarian ? (
          <LibrarianField
            id={fieldId}
            labelId={labelId}
            handle={marked}
            value={text}
            invalid={tooLong}
            librarian={librarian}
            onChange={type}
            onKeyDown={(event) => {
              if (event.key === "Enter" && (event.metaKey || event.ctrlKey)) {
                event.preventDefault();
                send();
              }
            }}
          />
        ) : (
          <textarea
            id={fieldId}
            ref={field}
            value={text}
            onChange={(event) => type(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter" && (event.metaKey || event.ctrlKey)) {
                event.preventDefault();
                send();
              }
            }}
          />
        )}
        {tooLong && (
          <span className="hint" role="status">
            That’s longer than I can take in one go. Trim it, or send the first part and I’ll ask for the
            rest.
          </span>
        )}
      </div>
    </>
  );
  const messages = (
    <>
      {note && <p className="iv-note">{note}</p>}
      {/* In the Librarian's box the heard words, and Again, Type and Send, say this already (UI Design, 2026-12-07);
          only a microphone that stopped by itself is worth a line. */}
      {mode === "transcript" && text.includes(lastHeard.current) && (micStopped || !librarian) && (
        <p className="iv-note">
          {micStopped
            ? "The microphone stopped. Here’s what I heard."
            : "This is what I heard. Fix anything, then send it."}
        </p>
      )}
      {speech.error && (
        <p className="message" role="status">
          {speech.error}
        </p>
      )}
      {micStopped && mode === "typing" && (
        <p className="message" role="status">
          The microphone stopped before I heard anything. You can try again or type your answer.
        </p>
      )}
    </>
  );
  const buttons = (
    <div className={librarian ? "iv-row lib-afoot" : "iv-row"}>
      {canSpeak && (
        <Button
          variant="secondary"
          onClick={record}
          aria-label={mode === "transcript" ? "Record again" : undefined}
        >
          <MicIcon />{" "}
          {mode === "transcript" ? (
            // On a phone the full labels put Send on a second row; the microphone already says "record".
            <>
              <span className="label-wide">Record again</span>
              <span className="label-phone">Again</span>
            </>
          ) : (
            "Speak"
          )}
        </Button>
      )}
      {mode === "transcript" && (
        <button
          type="button"
          className="button button-quiet"
          aria-label="Type instead"
          onClick={() => setMode("typing")}
        >
          <span className="label-wide">Type instead</span>
          <span className="label-phone">Type</span>
        </button>
      )}
      {/* Only while the field is empty: a mis-tap beside Send must never cost the member their words. */}
      {empty && onSkip && (
        <button type="button" className="button button-quiet" onClick={onSkip}>
          Skip
        </button>
      )}
      {aside}
      <span className="iv-grow" />
      {draftSaved && <span className="iv-saved">Saved</span>}
      <Button
        onClick={send}
        disabled={tooLong}
        aria-busy={busy}
        aria-label="Send answer"
        aria-keyshortcuts="Meta+Enter Control+Enter"
      >
        <span className="label-wide">Send answer</span>
        <span className="label-phone">Send</span>
      </Button>
    </div>
  );

  return (
    <>
      {librarian ? (
        // The answer card (LibDesktop): "Your answer", the field, and Speak, Skip and Send in its footer.
        <div className="surf lib-card">
          <p className="lib-card-lab" aria-hidden="true">
            Your answer
          </p>
          {fieldBlock}
          {/* Nothing typographic sits on the floor under the box: what the microphone says goes inside it. */}
          <div className="lib-msgs">{messages}</div>
          {buttons}
        </div>
      ) : (
        fieldBlock
      )}
      {!librarian && messages}
      {!librarian && buttons}
      {exit && (
        // AddingEnough: the Speak button's kind, never red. Beside "Adding to your book" on a wide screen, full width
        // under the box on a phone. The label cross-fades as words come and go.
        <div className="iv-exit">
          <Button
            variant="secondary"
            className="iv-exit-go"
            disabled={tooLong}
            aria-busy={exit.busy || undefined}
            // While busy the label is hidden, so the button keeps a name.
            aria-label={exit.busy ? "Writing the changes" : undefined}
            onClick={() => {
              if (!exit.busy) exit.onFinish(empty ? undefined : text.trim());
            }}
          >
            <span key={empty ? "empty" : "words"} className="iv-exit-label">
              {empty ? exit.label : exit.labelWithWords}
            </span>
          </Button>
        </div>
      )}
      {exit?.problem}
    </>
  );
}

export function readDraft(key: string): string {
  try {
    return localStorage.getItem(key) ?? "";
  } catch {
    return "";
  }
}

function writeDraft(key: string, text: string) {
  try {
    if (text.trim()) localStorage.setItem(key, text);
    else localStorage.removeItem(key);
  } catch {
    // Storage can be unavailable (private windows); the answer is still sent normally.
  }
}

/** Put words into a question's draft, so its panel opens with them. */
export function keepDraft(key: string, text: string) {
  writeDraft(key, text);
}

export function clearDraft(key: string) {
  writeDraft(key, "");
}

const DRAFT_PREFIX = "trove_interview_draft:";

/**
 * Words saved under any question but this one. Drafts are cleared once they're sent, so these were never
 * sent: another screen moved the interview on while they were being typed. Takes them out of storage.
 */
export function takeOrphanDrafts(userId: string, current: string): string[] {
  const mine = `${DRAFT_PREFIX}${userId}:`;
  const found: string[] = [];
  try {
    for (const key of Object.keys(localStorage)) {
      if (!key.startsWith(mine) || key === current || key.startsWith(`${mine}reading:`)) continue;
      const text = localStorage.getItem(key);
      localStorage.removeItem(key);
      if (text?.trim()) found.push(text);
    }
  } catch {
    // Nothing to recover.
  }
  return found;
}

export function draftKeyFor(userId: string, question: string): string {
  return `${DRAFT_PREFIX}${userId}:${question}`;
}

/** Remove every saved draft on this browser. For sign-out, on a computer members may share. */
export function clearAllDrafts() {
  try {
    for (const key of Object.keys(localStorage)) {
      if (key.startsWith(DRAFT_PREFIX)) localStorage.removeItem(key);
    }
  } catch {
    // Nothing was stored, then.
  }
}
