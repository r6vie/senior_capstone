import { type ReactNode, useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { Button } from "../../ui/Button";
import { DRAFT_PREFIX } from "./drafts";
import {
  type Dictation,
  type LibrarianContext,
  LibrarianField,
  type LibrarianFieldHandle,
} from "./librarian/LibrarianField";
import { type Heard, hear, STEADY_MS, steady } from "./librarian/looks";
import { speechSupported, useSpeech } from "./useSpeech";
import { Waveform } from "./Waveform";

// The member's answer to one question, typed or spoken. Speaking writes into the field as the words are heard
// (DictateInline2, Josef 2026-12-08): the answer stays in view, the words still being heard are greyed, and after Stop
// they are simply part of the answer. What's heard always goes on at the end, wherever the caret is, so the member can
// go back and fix a word mid-dictation and keep talking (Josef, 2026-12-08). Drafts are kept in localStorage per question, so leaving mid-answer loses
// nothing.

type Mode = "typing" | "recording";

// The API's limit on one answer. A long dictation can pass it, and it's likely the member's best one.
export const MAX_ANSWER_LENGTH = 5000;

/** Stop: a square, as on any recorder. */
function StopIcon({ size = 14 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 14 14" aria-hidden="true">
      <rect x="1.5" y="1.5" width="11" height="11" rx="1.5" fill="currentColor" />
    </svg>
  );
}

function MicIcon({ size = 18 }: { size?: number }) {
  return (
    <svg
      width={size}
      height={size}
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

/** The words said, put in between what was before the caret and after it: one space either side, and none where the
 *  text already breaks there (so words said after a line break start the new paragraph). */
export function withSpeech(before: string, words: string, after: string): string {
  if (!words) return before + after;
  const lead = before && !/\s$/.test(before) ? " " : "";
  const tail = after && !/^\s/.test(after) ? " " : "";
  return before + lead + words + tail + after;
}

/** The answer while dictating: the words shown, and what the Librarian may read of them (looks.ts: a word counts once
 *  it has stood for STEADY_MS), with the words still being heard (not yet final) marked to be greyed. */
export function dictating(
  before: string,
  after: string,
  heard: Heard,
  settledWords: number,
  now: number,
): { shown: string; dictation: Dictation } {
  const words = heard.words.join(" ");
  const shown = withSpeech(before, words, after);
  const read = steady(heard, now);
  const text = withSpeech(before, read, after);
  const start = before.length + (before && words && !/\s$/.test(before) ? 1 : 0);
  const from = read ? start + read.length : before.length;
  let live: Dictation["live"] = null;
  if (settledWords < heard.words.length) {
    const offset = heard.words.slice(0, settledWords).reduce((sum, word) => sum + word.length + 1, 0);
    live = { start: start + offset, end: start + words.length };
  }
  return { shown, dictation: { text, from, by: shown.length - text.length, live } };
}

/** An edit to the field while dictating. `shown` is the answer (`typedLength` characters of it) with the words heard
 *  after it; `next` is the field after the edit. Words heard that the edit reached, and any before them, become the
 *  member's (`taken`); the words after the edit stay the recognizer's, still to be settled, and `text` is how they
 *  end the field. An edit in the typed part leaves all of them coming. */
export function keptDictation(
  shown: string,
  typedLength: number,
  words: string[],
  next: string,
): { taken: number; text: string } {
  let prefix = 0;
  while (prefix < shown.length && prefix < next.length && shown[prefix] === next[prefix]) prefix++;
  let suffix = 0;
  while (
    suffix < shown.length - prefix &&
    suffix < next.length - prefix &&
    shown[shown.length - 1 - suffix] === next[next.length - 1 - suffix]
  )
    suffix++;
  const editEnd = shown.length - suffix;
  // Where each word heard starts in `shown`, after the space that joins it on.
  let at = shown.length - words.join(" ").length;
  const starts = words.map((word) => {
    const start = at;
    at += word.length + 1;
    return start;
  });
  const taken = editEnd <= typedLength ? 0 : starts.filter((start) => start < editEnd).length;
  if (taken === words.length) return { taken, text: "" };
  // From the edge of the typed text, or from the space before the first word still coming.
  const from = taken === 0 ? typedLength : (starts[taken] ?? shown.length) - 1;
  const text = shown.slice(from);
  return next.endsWith(text) ? { taken, text } : { taken: words.length, text: "" };
}

const NO_ONE_HEARD: Heard = { words: [], since: [] };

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
  // How many of the words heard this recording are already part of `text`: the member edited into the words being
  // dictated (or typed after them), and from then on those are theirs. What's heard after them goes on at the end.
  const [taken, setTaken] = useState(0);
  // Where the caret goes once listening ends: after the last word said.
  const caretAfter = useRef<number | null>(null);
  // The textarea's selection while dictating, kept across the words put in at the end.
  const selection = useRef<[number, number] | null>(null);
  // Each word heard and when it last changed (looks.ts), and a clock so words become steady without new results.
  const [heard, setHeard] = useState<Heard>(NO_ONE_HEARD);
  const [now, setNow] = useState(() => Date.now());
  // Send (or the adding round's way out) pressed while dictating (Josef, 2026-12-09): listening stops, and once its
  // last words are in the field the whole answer goes, in the one tap. `waiting` says which button is on its way.
  const afterListening = useRef<((answer: string) => void) | null>(null);
  const [waiting, setWaiting] = useState<"send" | "finish" | null>(null);

  useEffect(() => {
    if (mode !== "recording") return;
    setHeard((before) => hear(before, speech.transcript, Date.now()));
    setNow(Date.now());
  }, [mode, speech.transcript]);
  useEffect(() => {
    if (mode !== "recording" || !librarian) return;
    const timer = setInterval(() => setNow(Date.now()), STEADY_MS / 6);
    return () => clearInterval(timer);
  }, [mode, librarian]);

  const settledWords = speech.settled.split(/\s+/).filter(Boolean).length;
  const tail: Heard = { words: heard.words.slice(taken), since: heard.since.slice(taken) };
  const live =
    mode === "recording" ? dictating(text, "", tail, Math.max(0, settledWords - taken), now) : null;
  const shown = live ? live.shown : text;

  // Save the draft quietly a moment after the member stops typing. While dictating, the draft is the words shown,
  // saved as they come (below): an edit then mustn't save the answer without them.
  const dictatingNow = mode === "recording";
  useEffect(() => {
    if (dictatingNow) return;
    const timer = setTimeout(() => writeDraft(draftKey, text), 600);
    return () => clearTimeout(timer);
  }, [draftKey, text, dictatingNow]);

  // Dictated words count as typed: leaving or refreshing mid-recording mustn't lose them.
  const shownWhileListening = live?.shown;
  useEffect(() => {
    if (shownWhileListening !== undefined && speech.transcript.trim())
      writeDraft(draftKey, shownWhileListening);
  }, [shownWhileListening, speech.transcript, draftKey]);

  // Final results can arrive just after Stop, so the words become the answer once listening has really ended. The
  // field only ever gains words here: an empty recording leaves what the member typed alone.
  useEffect(() => {
    if (mode !== "recording" || speech.listening) return;
    const words = speech.transcript.split(/\s+/).filter(Boolean).slice(taken).join(" ");
    const next = withSpeech(text, words, "");
    caretAfter.current = next.length;
    setText(next);
    setMicStopped(speech.dropped);
    setHeard(NO_ONE_HEARD);
    setMode("typing");
    const then = afterListening.current;
    afterListening.current = null;
    setWaiting(null);
    then?.(next);
  }, [mode, speech.listening, speech.transcript, speech.dropped, taken, text]);

  // Words put in at the end mustn't move the member's caret in the textarea (the marked field keeps its own).
  useLayoutEffect(() => {
    const area = field.current;
    const at = selection.current;
    if (!shownWhileListening || !area || !at || document.activeElement !== area) return;
    area.setSelectionRange(at[0], at[1]);
  }, [shownWhileListening]);

  // Speak becomes Stop and back; keep keyboard focus where the member is working: on the button while listening, then
  // in the field with the caret after the last word said.
  // biome-ignore lint/correctness/useExhaustiveDependencies: only a change of mode moves focus
  useEffect(() => {
    if (previousMode.current === mode) return;
    previousMode.current = mode;
    if (mode === "recording") {
      stopButton.current?.focus();
      return;
    }
    const at = caretAfter.current;
    caretAfter.current = null;
    if (at === null) focusField();
    else if (librarian) marked.current?.placeCaret(at);
    else {
      field.current?.focus();
      field.current?.setSelectionRange(at, at);
    }
  }, [mode]);

  function record() {
    setTaken(0);
    caretAfter.current = null;
    setHeard(NO_ONE_HEARD);
    setNow(Date.now());
    setMicStopped(false);
    speech.start();
    setMode("recording");
  }

  // Typing answers what the microphone said: its line goes on the first keystroke (QC 2026-12-07).
  function type(next: string) {
    if (live) {
      const kept = keptDictation(live.shown, text.length, tail.words, next);
      setText(next.slice(0, next.length - kept.text.length));
      setTaken(taken + kept.taken);
    } else setText(next);
    if (speech.error) speech.clearError();
    if (micStopped) setMicStopped(false);
  }

  const tooLong = shown.length > MAX_ANSWER_LENGTH;
  const empty = !text.trim();
  // The words in the box, dictated ones too: what the adding round's way out would take with it.
  const shownEmpty = !shown.trim();
  const listening = mode === "recording";

  function sendAnswer(answer: string) {
    if (answer.length > MAX_ANSWER_LENGTH) return;
    if (!answer.trim()) {
      focusField();
      return;
    }
    // The Librarian has something to say before these words go: the field stays, and the next Send sends.
    if (marked.current?.holdSend(answer)) return;
    onSend(answer.trim());
  }

  // While dictating, the last words are still on their way: stop, and do this with the answer once they are in.
  function whenHeard(which: "send" | "finish", then: (answer: string) => void) {
    if (afterListening.current) return;
    afterListening.current = then;
    setWaiting(which);
    speech.stop();
  }

  function send() {
    if (tooLong) return;
    // From the press: a note not yet drawing is dropped, even while the last dictated words come in. (An empty Send
    // only puts the keyboard back in the field.)
    if (listening || !empty) marked.current?.sent();
    if (listening) whenHeard("send", sendAnswer);
    else sendAnswer(text);
  }

  function finish(onFinish: AnswerExit["onFinish"]) {
    marked.current?.sent();
    if (listening) whenHeard("finish", (answer) => onFinish(answer.trim() || undefined));
    else onFinish(empty ? undefined : text.trim());
  }

  const keys = (event: { key: string; metaKey: boolean; ctrlKey: boolean; preventDefault(): void }) => {
    if (event.key === "Enter" && (event.metaKey || event.ctrlKey)) {
      event.preventDefault();
      send();
    }
  };

  const fieldBlock = (
    <div className={`field iv-answer${librarian ? " lib-answer" : ""}`} data-invalid={tooLong || undefined}>
      <label htmlFor={fieldId} id={labelId} className="iv-visually-hidden">
        Your answer
      </label>
      {librarian ? (
        <LibrarianField
          id={fieldId}
          labelId={labelId}
          handle={marked}
          value={shown}
          invalid={tooLong}
          librarian={librarian}
          dictation={live?.dictation ?? null}
          onChange={type}
          onKeyDown={keys}
        />
      ) : (
        <textarea
          id={fieldId}
          ref={field}
          value={shown}
          onChange={(event) => type(event.target.value)}
          onSelect={(event) => {
            selection.current = [event.currentTarget.selectionStart, event.currentTarget.selectionEnd];
          }}
          onKeyDown={keys}
        />
      )}
      {tooLong && (
        <span className="hint" role="status">
          That’s longer than I can take in one go. Trim it, or send the first part and I’ll ask for the rest.
        </span>
      )}
    </div>
  );
  const messages = (
    <>
      {note && <p className="iv-note">{note}</p>}
      {micStopped && !listening && text.trim() && (
        <p className="iv-note">The microphone stopped. Here’s what I heard.</p>
      )}
      {speech.error && (
        <p className="message" role="status">
          {speech.error}
        </p>
      )}
      {micStopped && !listening && !text.trim() && (
        <p className="message" role="status">
          The microphone stopped before I heard anything. You can try again or type your answer.
        </p>
      )}
    </>
  );
  const footClass = librarian ? "iv-row lib-afoot" : "iv-row";
  // One foot, listening or not (Josef, 2026-12-09): Speak itself turns into Stop while listening, the waveform beside it,
  // and Send where it always is. No Cancel: dictated words are never thrown away by a button; they are edited like any.
  const buttons = (
    <div className={listening ? `${footClass} iv-listening` : footClass}>
      {canSpeak && (
        <button
          type="button"
          ref={stopButton}
          className="button button-secondary iv-speak"
          onClick={listening ? () => speech.stop() : record}
        >
          {/* Both labels in one place, the other unseen, so the button is as wide either way. */}
          <span
            className="iv-speak-label"
            data-shown={!listening || undefined}
            aria-hidden={listening || undefined}
          >
            <MicIcon /> Speak
          </span>
          <span
            className="iv-speak-label"
            data-shown={listening || undefined}
            aria-hidden={!listening || undefined}
          >
            <StopIcon /> Stop
          </span>
        </button>
      )}
      {listening && (
        <>
          <Waveform />
          <span className="iv-visually-hidden" role="status">
            Listening
          </span>
        </>
      )}
      {/* Only while the field is empty: a mis-tap beside Send must never cost the member their words. */}
      {empty && onSkip && !listening && (
        <button type="button" className="button button-quiet" onClick={onSkip}>
          Skip
        </button>
      )}
      {!listening && aside}
      {!listening && <span className="iv-grow" />}
      {/* While listening, Send stops, waits for the last words, and sends them all. */}
      <Button
        onClick={send}
        disabled={tooLong}
        aria-busy={busy || waiting === "send"}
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
            aria-busy={exit.busy || waiting === "finish" || undefined}
            // While busy the label is hidden, so the button keeps a name.
            aria-label={exit.busy ? "Writing the changes" : undefined}
            onClick={() => {
              if (!exit.busy) finish(exit.onFinish);
            }}
          >
            <span key={shownEmpty ? "empty" : "words"} className="iv-exit-label">
              {shownEmpty ? exit.label : exit.labelWithWords}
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

export { clearAllDrafts } from "./drafts";
