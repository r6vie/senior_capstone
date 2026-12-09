import { useCallback, useEffect, useRef, useState } from "react";

// The browser's built-in speech recognition (trove.md §4: no new service). Chrome and Safari expose it
// as webkitSpeechRecognition; where neither exists, the interview hides Speak and the member types.

interface RecognitionResult {
  isFinal: boolean;
  0: { transcript: string };
}

interface RecognitionEvent {
  resultIndex: number;
  results: ArrayLike<RecognitionResult>;
}

interface Recognition {
  continuous: boolean;
  interimResults: boolean;
  lang: string;
  onresult: ((event: RecognitionEvent) => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null;
  start(): void;
  stop(): void;
  abort(): void;
}

type RecognitionConstructor = new () => Recognition;

function recognitionConstructor(): RecognitionConstructor | null {
  if (typeof window === "undefined") return null;
  const scope = window as unknown as {
    SpeechRecognition?: RecognitionConstructor;
    webkitSpeechRecognition?: RecognitionConstructor;
  };
  return scope.SpeechRecognition ?? scope.webkitSpeechRecognition ?? null;
}

export function speechSupported(): boolean {
  return recognitionConstructor() !== null;
}

const ERRORS: Record<string, string> = {
  "not-allowed": "The browser didn’t allow the microphone. You can type your answer instead.",
  "service-not-allowed": "The browser didn’t allow the microphone. You can type your answer instead.",
  "audio-capture": "No microphone was found. You can type your answer instead.",
  network: "Speech recognition needs a connection. You can type your answer instead.",
};

// Recognition ends by itself all the time: Chrome after a pause or a few seconds of silence, Safari sooner, and both
// when the page is hidden. While the member hasn't pressed Stop or Cancel, each end starts it again, quietly, keeping
// the words. Only a recognizer that keeps ending as soon as it starts, with nothing heard, is given up on.
const MAX_QUICK_ENDS = 6;
const QUICK_END_MS = 1000;
// How long Stop waits for the browser to end recognition before ending it here.
export const STOP_GRACE_MS = 1500;

// The page is in front of the member: a hidden tab or a window behind another can't be listened in.
function foreground(): boolean {
  return (
    document.visibilityState !== "hidden" && (typeof document.hasFocus !== "function" || document.hasFocus())
  );
}

function joined(left: string, right: string): string {
  return [left.trim(), right.trim()].filter(Boolean).join(" ");
}

export function useSpeech() {
  const recognition = useRef<Recognition | null>(null);
  const finalText = useRef("");
  const interimText = useRef("");
  // True from Speak until Stop, Cancel or an error: any other end is the browser giving up by itself.
  const wanted = useRef(false);
  // Ends in a row that came right after a start, with nothing heard: a recognizer that can't run here.
  const quickEnds = useRef(0);
  const startedAt = useRef(0);
  const heardThisRun = useRef(false);
  // Listening is paused while the page is hidden; it picks up again when the member comes back.
  const paused = useRef(false);
  const restartTimer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const stopTimer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const [listening, setListening] = useState(false);
  const [transcript, setTranscript] = useState("");
  // The part of the transcript the browser has settled (its final results); the rest is still being heard.
  const [settled, setSettled] = useState("");
  const [dropped, setDropped] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Ends this recognition here, keeping the words in flight, without waiting for its onend. Safari sends no onend
  // after refusing the microphone ("Don't Allow"), so waiting for one would leave the box listening for good.
  const settle = useCallback((which: Recognition) => {
    if (recognition.current !== which) return;
    clearTimeout(stopTimer.current);
    finalText.current = joined(finalText.current, interimText.current);
    interimText.current = "";
    setTranscript(finalText.current);
    setSettled(finalText.current);
    recognition.current = null;
    which.abort();
    setListening(false);
  }, []);

  // Stops hearing for now, keeping every word, while the member still wants to dictate.
  const pause = useCallback(() => {
    paused.current = true;
    clearTimeout(restartTimer.current);
    finalText.current = joined(finalText.current, interimText.current);
    interimText.current = "";
    setTranscript(finalText.current);
    setSettled(finalText.current);
    const current = recognition.current;
    if (current) {
      current.onend = null;
      current.onerror = null;
      current.onresult = null;
      current.abort();
    }
  }, []);

  const listen = useCallback(() => {
    const Constructor = recognitionConstructor();
    if (!Constructor) return;
    const next = new Constructor();
    next.continuous = true;
    next.interimResults = true;
    next.lang = navigator.language || "en-US";
    next.onresult = (event) => {
      let interim = "";
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const result = event.results[i];
        if (!result) continue;
        // Some browsers run final results together, so the space is ours to add.
        if (result.isFinal) finalText.current = joined(finalText.current, result[0].transcript);
        else interim += result[0].transcript;
      }
      interimText.current = interim;
      quickEnds.current = 0;
      heardThisRun.current = true;
      setTranscript(joined(finalText.current, interim));
      setSettled(finalText.current);
    };
    next.onerror = (event) => {
      if (event.error === "aborted" || event.error === "no-speech") return;
      // A browser that won't listen in the background (the window left, the tab hidden) is a pause, not a refusal:
      // the member said yes when they pressed Speak, and coming back picks up again.
      if (wanted.current && !foreground()) {
        pause();
        return;
      }
      wanted.current = false;
      setError(ERRORS[event.error] ?? "Speech recognition stopped. You can type your answer instead.");
      settle(next);
    };
    next.onend = () => {
      // Words still in flight when recognition ended are the last thing the member said. Keep them.
      finalText.current = joined(finalText.current, interimText.current);
      interimText.current = "";
      setTranscript(finalText.current);
      setSettled(finalText.current);
      if (recognition.current !== next) return;
      clearTimeout(stopTimer.current);
      if (wanted.current) {
        if (paused.current || !foreground()) {
          pause();
          return;
        }
        const quick = !heardThisRun.current && Date.now() - startedAt.current < QUICK_END_MS;
        quickEnds.current = quick ? quickEnds.current + 1 : 0;
        if (quickEnds.current <= MAX_QUICK_ENDS) {
          const again = () => {
            if (!wanted.current || recognition.current !== next) return;
            try {
              listen();
            } catch {
              wanted.current = false;
              recognition.current = null;
              setDropped(true);
              setListening(false);
            }
          };
          // Straight away after a stretch of listening; a little later after each end that came as it started.
          clearTimeout(restartTimer.current);
          if (quick) restartTimer.current = setTimeout(again, 150 * quickEnds.current);
          else again();
          return;
        }
        wanted.current = false;
        setDropped(true);
      }
      recognition.current = null;
      setListening(false);
    };
    recognition.current = next;
    startedAt.current = Date.now();
    heardThisRun.current = false;
    next.start();
  }, [settle, pause]);

  const start = useCallback(() => {
    clearTimeout(stopTimer.current);
    recognition.current?.abort();
    finalText.current = "";
    interimText.current = "";
    quickEnds.current = 0;
    paused.current = false;
    wanted.current = true;
    setTranscript("");
    setSettled("");
    setDropped(false);
    setError(null);
    listen();
    setListening(true);
  }, [listen]);

  const stop = useCallback(() => {
    wanted.current = false;
    clearTimeout(restartTimer.current);
    const current = recognition.current;
    if (!current || paused.current) {
      paused.current = false;
      recognition.current = null;
      current?.abort();
      setListening(false);
      return;
    }
    current.stop();
    // A browser that never ends still lets Stop work.
    clearTimeout(stopTimer.current);
    stopTimer.current = setTimeout(() => settle(current), STOP_GRACE_MS);
  }, [settle]);

  const clearError = useCallback(() => setError(null), []);

  const cancel = useCallback(() => {
    wanted.current = false;
    paused.current = false;
    clearTimeout(stopTimer.current);
    clearTimeout(restartTimer.current);
    recognition.current?.abort();
    setListening(false);
  }, []);

  // Back in the window: listening picks up where it paused.
  useEffect(() => {
    const back = () => {
      if (!wanted.current || !paused.current || !foreground()) return;
      paused.current = false;
      quickEnds.current = 0;
      try {
        listen();
      } catch {
        wanted.current = false;
        recognition.current = null;
        setDropped(true);
        setListening(false);
      }
    };
    const away = () => {
      if (wanted.current && document.visibilityState === "hidden") pause();
    };
    const visibility = () => (document.visibilityState === "hidden" ? away() : back());
    document.addEventListener("visibilitychange", visibility);
    window.addEventListener("focus", back);
    return () => {
      document.removeEventListener("visibilitychange", visibility);
      window.removeEventListener("focus", back);
    };
  }, [listen, pause]);

  useEffect(
    () => () => {
      wanted.current = false;
      clearTimeout(stopTimer.current);
      clearTimeout(restartTimer.current);
      recognition.current?.abort();
    },
    [],
  );

  return { listening, transcript, settled, dropped, error, start, stop, cancel, clearError };
}
