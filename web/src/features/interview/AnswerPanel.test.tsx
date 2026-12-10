import { act, fireEvent, render, screen } from "@testing-library/react";
import { AnswerPanel, keptDictation } from "./AnswerPanel";
import { STOP_GRACE_MS } from "./useSpeech";

// A stand-in for the browser's speech recognition, driven by hand.
class FakeRecognition {
  static instances: FakeRecognition[] = [];
  continuous = false;
  interimResults = false;
  lang = "";
  onresult: ((event: unknown) => void) | null = null;
  onerror: ((event: { error: string }) => void) | null = null;
  onend: (() => void) | null = null;
  constructor() {
    FakeRecognition.instances.push(this);
  }
  start() {}
  stop() {
    this.onend?.();
  }
  abort() {}
  say(transcript: string, isFinal = true) {
    act(() => {
      this.onresult?.({ resultIndex: 0, results: [Object.assign({ isFinal }, { 0: { transcript } })] });
    });
  }
  die() {
    act(() => this.onend?.());
  }
}

function microphone(): FakeRecognition {
  const latest = FakeRecognition.instances.at(-1);
  if (!latest) throw new Error("Nothing is listening.");
  return latest;
}

function field() {
  return screen.getByLabelText("Your answer") as HTMLTextAreaElement;
}

function click(name: string | RegExp) {
  fireEvent.click(screen.getByRole("button", { name }));
}

describe("AnswerPanel in the Librarian's box", () => {
  beforeEach(() => {
    localStorage.clear();
    FakeRecognition.instances = [];
    vi.stubGlobal("SpeechRecognition", FakeRecognition);
    const librarian = { client: {} as never, interviewId: "i1", questionId: "q1", view: null, say: () => {} };
    render(
      <AnswerPanel draftKey="draft" busy={false} onSend={() => {}} onSkip={() => {}} librarian={librarian} />,
    );
  });
  afterEach(() => vi.unstubAllGlobals());

  it("listens with the answer in view: Speak turns into Stop in its place, the waveform beside it, and no Cancel", () => {
    const speak = screen.getByRole("button", { name: /Speak/ });
    click(/Speak/);
    const foot = document.querySelector(".lib-card .lib-afoot");
    expect(foot?.querySelector("canvas.iv-wave")).toBeTruthy();
    // The same button, now Stop; Send still there, and it works (it stops, then sends).
    expect(screen.getByRole("button", { name: "Stop" })).toBe(speak);
    expect(screen.queryByRole("button", { name: "Cancel" })).toBeNull();
    expect(screen.getByRole("button", { name: "Send answer" })).toHaveProperty("disabled", false);
    expect(screen.getByRole("status").textContent).toBe("Listening");
    expect(screen.getByRole("textbox", { name: "Your answer" })).toBeTruthy();
    microphone().say("Words.");
    expect(screen.getByRole("textbox", { name: "Your answer" }).textContent).toBe("Words.");
    click("Stop");
    expect(screen.queryByText(/This is what I heard/)).toBeNull();
    expect(document.querySelector(".lib-card ~ p")).toBeNull();
  });

  it("greys the words still being heard, and only those", () => {
    click(/Speak/);
    microphone().say("Settled words.");
    microphone().say("still coming", false);
    const live = document.querySelector(".lib-field .lib-live");
    expect(live?.textContent).toBe("still coming");
  });
});

describe("AnswerPanel with the microphone", () => {
  beforeEach(() => {
    localStorage.clear();
    FakeRecognition.instances = [];
    vi.stubGlobal("SpeechRecognition", FakeRecognition);
    render(<AnswerPanel draftKey="draft" busy={false} onSend={() => {}} onSkip={() => {}} />);
  });
  afterEach(() => vi.unstubAllGlobals());

  it("has short phone labels for the bar's buttons, with the full words as their names", () => {
    expect(
      screen.getByRole("button", { name: "Send answer" }).querySelector(".label-phone")?.textContent,
    ).toBe("Send");
    click(/Speak/);
    microphone().say("Words.");
    click("Stop");
    // After Stop the foot is Speak and Send again: no Record again or Type instead.
    expect(screen.getByRole("button", { name: /Speak/ })).toBeTruthy();
    expect(screen.queryByRole("button", { name: /Record again|Type instead/ })).toBeNull();
  });

  it("adds what was said after what was typed", () => {
    fireEvent.change(field(), { target: { value: "Three paragraphs I typed." } });
    click(/Speak/);
    microphone().say("One more thought.");
    click("Stop");
    expect(field().value).toBe("Three paragraphs I typed. One more thought.");
  });

  it("keeps the typed words in the field while listening, with the heard ones after them", () => {
    fireEvent.change(field(), { target: { value: "Typed." } });
    click(/Speak/);
    microphone().say("Heard", false);
    expect(field().value).toBe("Typed. Heard");
    expect(field().readOnly).toBe(false);
  });

  it("starts a new paragraph only when the typed text ended in a line break", () => {
    fireEvent.change(field(), { target: { value: "Typed.\n" } });
    click(/Speak/);
    microphone().say("Said.");
    click("Stop");
    expect(field().value).toBe("Typed.\nSaid.");
  });

  it("puts what was said on at the end, wherever the caret is", () => {
    fireEvent.change(field(), { target: { value: "First. Last." } });
    field().focus();
    field().setSelectionRange(6, 6);
    click(/Speak/);
    microphone().say("After.");
    click("Stop");
    expect(field().value).toBe("First. Last. After.");
    expect(field().selectionStart).toBe(19);
  });

  it("keeps an edit made while dictating, and goes on writing at the end", () => {
    fireEvent.change(field(), { target: { value: "I wrok at a store." } });
    click(/Speak/);
    microphone().say("We count", false);
    // The member fixes the typo while the words keep coming.
    fireEvent.change(field(), { target: { value: "I work at a store. We count" } });
    microphone().say("We count every shelf.");
    expect(field().value).toBe("I work at a store. We count every shelf.");
    microphone().say("It takes hours.");
    click("Stop");
    expect(field().value).toBe("I work at a store. We count every shelf. It takes hours.");
  });

  it("an edit into the words being heard makes them the member's, up to the edit; the rest stay the recognizer's", () => {
    click(/Speak/);
    microphone().say("We count every shelf on fried", false);
    fireEvent.change(field(), { target: { value: "We count each shelf on fried" } });
    expect(field().value).toBe("We count each shelf on fried");
    // The recognizer settles the words after the edit, and goes on: the member's word stays.
    microphone().say("We count every shelf on Friday morning", false);
    expect(field().value).toBe("We count each shelf on Friday morning");
    click("Stop");
    expect(field().value).toBe("We count each shelf on Friday morning");
  });

  it("leaves typed words alone when nothing was heard", () => {
    fireEvent.change(field(), { target: { value: "Three paragraphs I typed." } });
    click(/Speak/);
    click("Stop");
    expect(field().value).toBe("Three paragraphs I typed.");
    expect(screen.getByRole("button", { name: /Speak/ })).toBeTruthy();
  });

  it("Speak again adds to the answer, and every word said is kept", () => {
    fireEvent.change(field(), { target: { value: "Typed." } });
    click(/Speak/);
    microphone().say("First try.");
    click("Stop");
    click(/Speak/);
    microphone().say("Second try.");
    click("Stop");
    expect(field().value).toBe("Typed. First try. Second try.");
  });

  it("saves dictated words as they arrive, so leaving mid-recording loses nothing", () => {
    fireEvent.change(field(), { target: { value: "Typed." } });
    click(/Speak/);
    microphone().say("Heard so far");
    expect(localStorage.getItem("draft")).toBe("Typed. Heard so far");
  });

  it("has no button that throws dictated words away: the member edits them like any words", () => {
    fireEvent.change(field(), { target: { value: "Typed." } });
    click(/Speak/);
    microphone().say("Never mind.");
    expect(screen.queryByRole("button", { name: "Cancel" })).toBeNull();
    click("Stop");
    expect(field().value).toBe("Typed. Never mind.");
    expect(localStorage.getItem("draft")).toBe("Typed. Never mind.");
  });

  it("listens in the same foot without the Librarian: Stop where Speak was, and the waveform", () => {
    click(/Speak/);
    microphone().say("Words so far", false);
    expect(field().value).toBe("Words so far");
    expect(screen.getByRole("button", { name: "Stop" })).toBeTruthy();
    expect(document.querySelector("canvas.iv-wave")).toBeTruthy();
    expect(document.querySelector(".iv-rec")).toBeNull();
  });

  it("puts a space between final results", () => {
    click(/Speak/);
    microphone().say("One.");
    microphone().say("Two.");
    click("Stop");
    expect(field().value).toBe("One. Two.");
  });

  it("keeps listening when the browser ends recognition by itself, without losing words", () => {
    click(/Speak/);
    microphone().say("Before the gap.");
    const first = microphone();
    first.die();
    expect(microphone()).not.toBe(first);
    expect(screen.getByRole("button", { name: "Stop" })).toBeTruthy();
    microphone().say("After the gap.");
    click("Stop");
    expect(field().value).toBe("Before the gap. After the gap.");
  });

  it("keeps listening through long silences: every end the browser makes by itself starts it again", () => {
    vi.useFakeTimers();
    try {
      click(/Speak/);
      microphone().say("Before a long pause.");
      // Chrome gives up after some seconds of silence, again and again.
      for (let i = 0; i < 12; i++) {
        act(() => {
          vi.advanceTimersByTime(8000);
          microphone().onerror?.({ error: "no-speech" });
          microphone().onend?.();
        });
      }
      expect(screen.getByRole("button", { name: "Stop" })).toBeTruthy();
      microphone().say("And after it.");
      click("Stop");
      expect(field().value).toBe("Before a long pause. And after it.");
    } finally {
      vi.useRealTimers();
    }
  });

  it("pauses while the page is hidden and picks up when the member is back, keeping every word", () => {
    let state: DocumentVisibilityState = "visible";
    const visibility = vi.spyOn(document, "visibilityState", "get").mockImplementation(() => state);
    try {
      click(/Speak/);
      microphone().say("Before I left", false);
      const before = microphone();
      const aborted = vi.spyOn(before, "abort");
      state = "hidden";
      act(() => {
        document.dispatchEvent(new Event("visibilitychange"));
      });
      expect(aborted).toHaveBeenCalled();
      expect(screen.getByRole("button", { name: "Stop" })).toBeTruthy();
      expect(field().value).toBe("Before I left");
      state = "visible";
      act(() => {
        document.dispatchEvent(new Event("visibilitychange"));
      });
      expect(microphone()).not.toBe(before);
      microphone().say("and came back.");
      click("Stop");
      expect(field().value).toBe("Before I left and came back.");
    } finally {
      visibility.mockRestore();
    }
  });

  it("says so when the microphone really has stopped (it ends as soon as it starts), and keeps what it heard", () => {
    vi.useFakeTimers();
    try {
      click(/Speak/);
      microphone().say("What I got out.");
      microphone().die();
      for (let i = 0; i < 8; i++) {
        microphone().die();
        act(() => {
          vi.advanceTimersToNextTimer();
        });
      }
      expect(field().value).toBe("What I got out.");
      expect(screen.getByText("The microphone stopped. Here’s what I heard.")).toBeTruthy();
    } finally {
      vi.useRealTimers();
    }
  });

  it("a refused microphone stops listening at once, though the browser never ends (iOS Don't Allow)", () => {
    click(/Speak/);
    act(() => microphone().onerror?.({ error: "not-allowed" }));
    expect(screen.queryByRole("button", { name: "Stop" })).toBeNull();
    expect(screen.getByText(/The browser didn’t allow the microphone/)).toBeTruthy();
    expect(screen.getByRole("button", { name: /Speak/ })).toBeTruthy();
    // And again on the next tap, with no prompt this time.
    click(/Speak/);
    act(() => microphone().onerror?.({ error: "not-allowed" }));
    expect(screen.queryByRole("button", { name: "Stop" })).toBeNull();
  });

  it("the refused microphone's line goes on the first keystroke", () => {
    click(/Speak/);
    act(() => microphone().onerror?.({ error: "not-allowed" }));
    fireEvent.change(field(), { target: { value: "I" } });
    expect(screen.queryByText(/The browser didn’t allow the microphone/)).toBeNull();
  });

  it("an error mid-recording keeps the words heard, with no onend", () => {
    click(/Speak/);
    microphone().say("Heard this much.");
    act(() => microphone().onerror?.({ error: "network" }));
    expect(field().value).toBe("Heard this much.");
    expect(screen.queryByRole("button", { name: "Stop" })).toBeNull();
  });

  it("Stop still works when the browser never ends recognition", () => {
    vi.useFakeTimers();
    try {
      click(/Speak/);
      microphone().stop = () => {};
      microphone().say("Said before Stop.");
      click("Stop");
      expect(screen.getByRole("button", { name: "Stop" })).toBeTruthy();
      act(() => {
        vi.advanceTimersByTime(STOP_GRACE_MS);
      });
      expect(screen.queryByRole("button", { name: "Stop" })).toBeNull();
      expect(field().value).toBe("Said before Stop.");
    } finally {
      vi.useRealTimers();
    }
  });

  it("keeps what was heard when an error stops recording", () => {
    click(/Speak/);
    microphone().say("Heard this much.");
    act(() => {
      microphone().onerror?.({ error: "network" });
      microphone().onend?.();
    });
    expect(field().value).toBe("Heard this much.");
    expect(screen.getByText(/Speech recognition needs a connection/)).toBeTruthy();
  });
});

describe("Send while dictating (Josef, 2026-12-09)", () => {
  const onSend = vi.fn();
  const onFinish = vi.fn();
  // A browser that, like Chrome, settles the last words a moment after stop() and only then ends.
  function slowToEnd(last: string) {
    microphone().stop = function (this: FakeRecognition) {
      setTimeout(() => {
        this.say(last);
        this.die();
      }, 400);
    };
  }

  beforeEach(() => {
    localStorage.clear();
    onSend.mockReset();
    onFinish.mockReset();
    FakeRecognition.instances = [];
    vi.stubGlobal("SpeechRecognition", FakeRecognition);
    vi.useFakeTimers();
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  function panel(exit?: boolean) {
    render(
      <AnswerPanel
        draftKey="draft"
        busy={false}
        onSend={onSend}
        exit={
          exit
            ? { label: "That’s enough", labelWithWords: "Send this, then write the changes", onFinish }
            : undefined
        }
      />,
    );
  }
  const wait = (ms: number) =>
    act(() => {
      vi.advanceTimersByTime(ms);
    });

  it("stops listening, waits for the last words, and sends the whole answer in one tap", () => {
    panel();
    fireEvent.change(field(), { target: { value: "Typed first." } });
    click(/Speak/);
    slowToEnd("and the very last words");
    microphone().say("Said aloud", true);
    microphone().say("and the very", false);
    click("Send answer");
    // Not yet: the last words are still on their way, and Send shows it is working.
    expect(onSend).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Send answer" }).getAttribute("aria-busy")).toBe("true");
    wait(400);
    expect(onSend).toHaveBeenCalledTimes(1);
    expect(onSend).toHaveBeenCalledWith("Typed first. Said aloud and the very last words");
    expect(screen.queryByRole("button", { name: "Stop" })).toBeNull();
  });

  it("sends once however often Send is pressed while the words come in", () => {
    panel();
    click(/Speak/);
    slowToEnd("two");
    microphone().say("One", true);
    click("Send answer");
    click("Send answer");
    fireEvent.keyDown(field(), { key: "Enter", metaKey: true });
    wait(400);
    expect(onSend).toHaveBeenCalledTimes(1);
    expect(onSend).toHaveBeenCalledWith("One two");
  });

  it("sends with the keyboard's Send too", () => {
    panel();
    click(/Speak/);
    microphone().say("Said with keys", true);
    fireEvent.keyDown(field(), { key: "Enter", ctrlKey: true });
    expect(onSend).toHaveBeenCalledWith("Said with keys");
  });

  it("still sends when the browser never ends recognition", () => {
    panel();
    click(/Speak/);
    microphone().stop = () => {};
    microphone().say("Heard before Send", false);
    click("Send answer");
    expect(onSend).not.toHaveBeenCalled();
    wait(STOP_GRACE_MS);
    expect(onSend).toHaveBeenCalledWith("Heard before Send");
  });

  it("with nothing heard and nothing typed, stops and sends nothing", () => {
    panel();
    click(/Speak/);
    click("Send answer");
    expect(onSend).not.toHaveBeenCalled();
    expect(screen.queryByRole("button", { name: "Stop" })).toBeNull();
  });

  it("the adding round's way out takes the dictated words with it, the last ones too", () => {
    panel(true);
    click(/Speak/);
    slowToEnd("in the end");
    microphone().say("One more story", true);
    const out = screen.getByRole("button", { name: "Send this, then write the changes" });
    expect(out).toHaveProperty("disabled", false);
    fireEvent.click(out);
    expect(onFinish).not.toHaveBeenCalled();
    wait(400);
    expect(onFinish).toHaveBeenCalledTimes(1);
    expect(onFinish).toHaveBeenCalledWith("One more story in the end");
    expect(onSend).not.toHaveBeenCalled();
  });
});

describe("keptDictation", () => {
  const shown = "Typed. We count every shelf";
  const words = ["We", "count", "every", "shelf"];
  it("leaves every word heard coming after an edit in the typed part", () => {
    expect(keptDictation(shown, 6, words, "Typed! We count every shelf")).toEqual({
      taken: 0,
      text: " We count every shelf",
    });
  });
  it("takes the words up to an edit among them, and leaves the rest", () => {
    expect(keptDictation(shown, 6, words, "Typed. We count each shelf")).toEqual({
      taken: 3,
      text: " shelf",
    });
  });
  it("takes them all after an edit at the end", () => {
    expect(keptDictation(shown, 6, words, "Typed. We count every shelf.")).toEqual({ taken: 4, text: "" });
  });
});
