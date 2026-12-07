import { useCallback, useEffect, useRef, useState } from "react";
import { postEvents } from "../../../api/stream";
import type { Decision, LibrarianEvent, LibrarianRequest, Pick, Question } from "./contract";

// The search's state (docs/design/system.md, "Build handoff: Librarian search"): every key re-ranks the hand from
// the instant word match; a pause in typing asks the Librarian, who either picks books, asks one question, or
// says plainly that nothing fits. Typing again stops it. An answer to the question becomes a token in the field.

/** How long typing must pause before the Librarian is asked; the reading dots show from then. */
export const ASK_AFTER_MS = 700;
/** The word match runs on every key, but waits this long so a burst of keys sends one request. */
const WORDS_AFTER_MS = 40;
/** The Librarian is asked only about a need at least this long. */
const MIN_NEED = 3;

export type Phase =
  /** Nothing typed, or the member is typing: the hand follows the word match. */
  | "typing"
  /** The Librarian is reading: the spectacles and three dots end the field. */
  | "reading"
  | "question"
  | "answer"
  | "nothing";

/** An answer to the question, kept in the field as a token. */
export type Token = { question: string; reply: string; bookIds: string[] };

export type SearchState = {
  phase: Phase;
  /** Book ids from the word match, best first. */
  matched: string[];
  /** Books a chosen answer brings forward first. */
  favoured: string[];
  question: Question | null;
  picks: Pick[];
  heading: string;
};

const START: SearchState = {
  phase: "typing",
  matched: [],
  favoured: [],
  question: null,
  picks: [],
  heading: "",
};

export async function fetchWords(need: string, signal?: AbortSignal): Promise<string[]> {
  const response = await fetch(`/api/discovery/words?q=${encodeURIComponent(need)}`, {
    credentials: "same-origin",
    signal,
  });
  if (!response.ok) return [];
  const data = (await response.json()) as { book_ids?: string[] };
  return data.book_ids ?? [];
}

export function useLibrarianSearch({
  ask = postEvents,
  words = fetchWords,
}: {
  ask?: typeof postEvents;
  words?: typeof fetchWords;
} = {}) {
  const [text, setTextState] = useState("");
  const [tokens, setTokens] = useState<Token[]>([]);
  const [state, setState] = useState<SearchState>(START);
  const asking = useRef<AbortController | null>(null);
  const matching = useRef<AbortController | null>(null);
  const askTimer = useRef<ReturnType<typeof setTimeout>>(undefined);
  const wordsTimer = useRef<ReturnType<typeof setTimeout>>(undefined);

  const stop = useCallback(() => {
    clearTimeout(askTimer.current);
    asking.current?.abort();
    asking.current = null;
  }, []);

  useEffect(
    () => () => {
      stop();
      clearTimeout(wordsTimer.current);
      matching.current?.abort();
    },
    [stop],
  );

  const runAsk = useCallback(
    (need: string, answered: Token[]) => {
      stop();
      if (need.trim().length < MIN_NEED) return;
      const controller = new AbortController();
      asking.current = controller;
      const last = answered.at(-1);
      const body: LibrarianRequest = last
        ? { need: need.trim(), question: last.question, reply: last.reply }
        : { need: need.trim() };
      setState((now) => ({ ...now, phase: "reading", question: null, picks: [], heading: "" }));
      let decided: Decision | null = null;
      const onEvent = (raw: { event: string; data: unknown }) => {
        if (controller.signal.aborted) return;
        const message = raw as LibrarianEvent;
        switch (message.event) {
          case "words":
            setState((now) => ({ ...now, matched: message.data.book_ids }));
            break;
          case "decision":
            decided = message.data.decision;
            break;
          case "question":
            setState((now) => ({ ...now, phase: "question", question: message.data }));
            break;
          case "pick":
            // Each pick arrives already checked, so it leans out at once; later ones join it.
            setState((now) =>
              now.picks.some((pick) => pick.book_id === message.data.book_id) || now.picks.length >= 3
                ? now
                : { ...now, phase: "answer", picks: [...now.picks, message.data] },
            );
            break;
          case "heading":
            setState((now) => ({ ...now, heading: message.data.heading }));
            break;
          case "done":
            // The decision as it turned out: picks already shown stay, since each was checked on arrival.
            setState((now) => {
              if (message.data.decision === "nothing" && !now.picks.length)
                return { ...now, phase: "nothing" };
              if (message.data.decision === "ask" && now.question) return now;
              return now.picks.length ? { ...now, phase: "answer" } : { ...now, phase: "nothing" };
            });
            break;
        }
      };
      ask("/discovery/librarian", body, onEvent, controller.signal)
        .catch(() => {
          // Failures are quiet: the honest "nothing", never an error page.
          if (!controller.signal.aborted) setState((now) => ({ ...now, phase: "nothing" }));
        })
        .finally(() => {
          if (asking.current === controller) asking.current = null;
          if (!controller.signal.aborted && decided === null)
            setState((now) => (now.phase === "reading" ? { ...now, phase: "nothing" } : now));
        });
    },
    [ask, stop],
  );

  const match = useCallback(
    (need: string) => {
      clearTimeout(wordsTimer.current);
      matching.current?.abort();
      if (!need.trim()) {
        setState((now) => ({ ...now, matched: [] }));
        return;
      }
      wordsTimer.current = setTimeout(() => {
        const controller = new AbortController();
        matching.current = controller;
        words(need, controller.signal)
          .then((ids) => {
            if (!controller.signal.aborted) setState((now) => ({ ...now, matched: ids }));
          })
          .catch(() => undefined);
      }, WORDS_AFTER_MS);
    },
    [words],
  );

  /** A key: re-rank at once, and ask the Librarian once typing pauses. */
  const setText = useCallback(
    (value: string) => {
      setTextState(value);
      stop();
      setState((now) => ({ ...now, phase: "typing", question: null, picks: [], heading: "" }));
      match(value);
      if (value.trim().length >= MIN_NEED)
        askTimer.current = setTimeout(() => runAsk(value, tokens), ASK_AFTER_MS);
    },
    [match, runAsk, stop, tokens],
  );

  /** Enter: ask now rather than waiting for the pause. */
  const submit = useCallback(() => runAsk(text, tokens), [runAsk, text, tokens]);

  /** The member's answer to the question: it folds into a token, and the Librarian answers with it. */
  const answer = useCallback(
    (reply: string, bookIds: string[]) => {
      const question = state.question?.question ?? "";
      const next = [...tokens, { question, reply, bookIds }];
      setTokens(next);
      setState((now) => ({ ...now, question: null, favoured: bookIds }));
      runAsk(text, next);
    },
    [runAsk, state.question, text, tokens],
  );

  /** Esc on the question: the panel closes and the text stays. */
  const dismissQuestion = useCallback(() => {
    stop();
    setState((now) => ({ ...now, phase: "typing", question: null }));
  }, [stop]);

  /** A token's ×: the answer comes out again, and the Librarian looks again without it. */
  const removeToken = useCallback(
    (index: number) => {
      const next = tokens.filter((_, at) => at !== index);
      setTokens(next);
      setState((now) => ({ ...now, favoured: next.at(-1)?.bookIds ?? [] }));
      runAsk(text, next);
    },
    [runAsk, text, tokens],
  );

  /** Start again from an empty field. */
  const reset = useCallback(() => {
    stop();
    clearTimeout(wordsTimer.current);
    matching.current?.abort();
    setTextState("");
    setTokens([]);
    setState(START);
  }, [stop]);

  return { text, setText, submit, tokens, answer, dismissQuestion, removeToken, reset, ...state };
}
