import { act, fireEvent, render, screen } from "@testing-library/react";
import { AnswerPanel } from "./AnswerPanel";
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

  it("listens inside the box, with Cancel and Stop in its foot and no words under it", () => {
    click(/Speak/);
    expect(document.querySelector(".lib-card .lib-afoot")?.textContent).toBe("CancelStop");
    expect(screen.queryByText(/Speak naturally/)).toBeNull();
    expect(screen.getByRole("status").textContent).toBe("Listening");
    microphone().say("Words.");
    click("Stop");
    expect(screen.queryByText(/This is what I heard/)).toBeNull();
    expect(document.querySelector(".lib-card ~ p")).toBeNull();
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
    expect(
      screen.getByRole("button", { name: "Record again" }).querySelector(".label-phone")?.textContent,
    ).toBe("Again");
    expect(
      screen.getByRole("button", { name: "Type instead" }).querySelector(".label-phone")?.textContent,
    ).toBe("Type");
  });

  it("adds what was said after what was typed", () => {
    fireEvent.change(field(), { target: { value: "Three paragraphs I typed." } });
    click(/Speak/);
    microphone().say("One more thought.");
    click("Stop");
    expect(field().value).toBe("Three paragraphs I typed.\n\nOne more thought.");
  });

  it("leaves typed words alone when nothing was heard", () => {
    fireEvent.change(field(), { target: { value: "Three paragraphs I typed." } });
    click(/Speak/);
    click("Stop");
    expect(field().value).toBe("Three paragraphs I typed.");
    expect(screen.getByRole("button", { name: /Speak/ })).toBeTruthy();
  });

  it("Record again replaces only the last recording", () => {
    fireEvent.change(field(), { target: { value: "Typed." } });
    click(/Speak/);
    microphone().say("First try.");
    click("Stop");
    click(/Record again/);
    microphone().say("Second try.");
    click("Stop");
    expect(field().value).toBe("Typed.\n\nSecond try.");
  });

  it("Record again keeps a recording the member has since edited", () => {
    click(/Speak/);
    microphone().say("First try.");
    click("Stop");
    fireEvent.change(field(), { target: { value: "First try, fixed by hand" } });
    click(/Record again/);
    microphone().say("Second try.");
    click("Stop");
    expect(field().value).toBe("First try, fixed by hand\n\nSecond try.");
  });

  it("drops the transcript note once the words are all replaced", () => {
    click(/Speak/);
    microphone().say("What I said.");
    click("Stop");
    expect(screen.getByText(/This is what I heard/)).toBeTruthy();
    fireEvent.change(field(), { target: { value: "Something else entirely" } });
    expect(screen.queryByText(/This is what I heard/)).toBeNull();
  });

  it("saves dictated words as they arrive, so leaving mid-recording loses nothing", () => {
    fireEvent.change(field(), { target: { value: "Typed." } });
    click(/Speak/);
    microphone().say("Heard so far");
    expect(localStorage.getItem("draft")).toBe("Typed.\n\nHeard so far");
  });

  it("Cancel puts the draft back to what was typed", () => {
    fireEvent.change(field(), { target: { value: "Typed." } });
    click(/Speak/);
    microphone().say("Never mind.");
    click("Cancel");
    expect(localStorage.getItem("draft")).toBe("Typed.");
  });

  it("Cancel keeps what was typed", () => {
    fireEvent.change(field(), { target: { value: "Typed." } });
    click(/Speak/);
    microphone().say("Never mind.");
    click("Cancel");
    expect(field().value).toBe("Typed.");
  });

  it("shows the words as they're heard, with no made-up levels", () => {
    click(/Speak/);
    microphone().say("Words so far", false);
    expect(screen.getByText("Words so far")).toBeTruthy();
    expect(screen.getByText(/Speak naturally/)).toBeTruthy();
    expect(document.querySelector(".iv-wave")).toBeNull();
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

  it("says so when the microphone really has stopped, and keeps what it heard", () => {
    click(/Speak/);
    microphone().say("What I got out.");
    for (let i = 0; i < 4; i++) microphone().die();
    expect(field().value).toBe("What I got out.");
    expect(screen.getByText("The microphone stopped. Here’s what I heard.")).toBeTruthy();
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
