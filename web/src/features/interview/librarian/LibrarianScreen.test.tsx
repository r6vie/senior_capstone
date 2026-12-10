import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { session } from "../../../api/client";
import { AuthProvider } from "../../auth/AuthProvider";
import { answerOf, setAnswer } from "../answerField.testing";
import { createFakeInterviewClient, resetFakeInterview } from "../fakeInterviewClient";
import { InterviewPage } from "../InterviewPage";
import type {
  InterviewClient,
  InterviewState,
  LibrarianView,
  NotesLook,
  NotesReply,
} from "../interviewClient";

const QUIET: NotesReply = {
  silent: false,
  marks: { keep: [], add: [], erase: [] },
};

function asking(librarian: LibrarianView, questionId = "q2"): InterviewState {
  return {
    id: "me",
    stage: "asking",
    phase: "sweep",
    question: "Tell me about a time something you built broke.",
    questionId,
    canFinish: false,
    hasAnswers: true,
    lastTopic: null,
    librarian,
  };
}

const SECOND: LibrarianView = { answered: 1, marks: [], silent: false };

function client(overrides: Partial<InterviewClient> = {}, state: InterviewState = asking(SECOND)) {
  const base = createFakeInterviewClient("Hana", 0);
  return { ...base, current: async () => state, ...overrides } as InterviewClient;
}

function renderWith(interview: InterviewClient) {
  render(
    <AuthProvider>
      <MemoryRouter>
        <InterviewPage client={interview} />
      </MemoryRouter>
    </AuthProvider>,
  );
}

const field = () => screen.findByLabelText("Your answer");
const spectacles = () => document.querySelector(".iv-qmark svg")?.getAttribute("data-expression");
const spoken = () => document.querySelector('[aria-live="polite"].iv-visually-hidden')?.textContent ?? "";

describe("the question count", () => {
  beforeEach(() => {
    resetFakeInterview();
    localStorage.clear();
    localStorage.setItem("trove_interview_seen:anon", String(Date.now() - 60_000));
  });
  afterEach(() => session.clear());

  it("shows the API's count, not the turns, which include skips", async () => {
    // Fourteen turns, two of them skips: the API says this is question 12, the last.
    const shown = asking({ ...SECOND, answered: 14 }) as Extract<InterviewState, { stage: "asking" }>;
    renderWith(client({}, { ...shown, questionNumber: 12 }));
    expect(await screen.findByText("Question 12")).toBeTruthy();
    expect(screen.queryByText("Question 15")).toBeNull();
  });

  it("after a reload past the limit, shows no count and no needs-more note, from the API's state", async () => {
    // A fresh visit: the at-limit screen was never seen on this page, so only the API can say it.
    const reloaded = asking({ ...SECOND, answered: 18 }) as Extract<InterviewState, { stage: "asking" }>;
    renderWith(client({}, { ...reloaded, pastLimit: true, needsMore: true }));
    expect(await screen.findByText("The interview")).toBeTruthy();
    expect(screen.queryByText(/^Question/)).toBeNull();
    expect(screen.queryByText("I need a little more before I can write your book.")).toBeNull();
  });
});

describe("the Librarian", () => {
  beforeEach(() => {
    resetFakeInterview();
    localStorage.clear();
    // Here a moment ago: straight to the question, with no welcome back.
    localStorage.setItem("trove_interview_seen:anon", String(Date.now() - 60_000));
    sessionStorage.clear();
  });
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    vi.useRealTimers();
    session.clear();
  });

  it("marks the answer once a sentence is finished", async () => {
    const notes = vi.fn(
      async (_look: NotesLook): Promise<NotesReply> => ({
        silent: false,
        marks: {
          keep: [],
          add: [{ id: "m1", move: "strike", anchor: "leveraged", occurrence: 1, note: "used." }],
          erase: [],
        },
      }),
    );
    renderWith(client({ notes }));
    setAnswer(await field(), "I leveraged my skills to fix the build.");
    await waitFor(() => expect(notes).toHaveBeenCalledTimes(1));
    expect(notes.mock.calls[0]?.[0]).toMatchObject({
      questionId: "q2",
      text: "I leveraged my skills to fix the build.",
    });
    await waitFor(() => expect(document.querySelector('.lib-mark[data-move="strike"]')).toBeTruthy());
    expect(spoken()).toContain("Librarian crossed out leveraged, wrote used.");
    // The handwriting is ink only; the words reach screen readers once, through the live region.
    expect(document.querySelector(".lib-ink")?.getAttribute("aria-hidden")).toBe("true");
    // Its line opens for the note; the member's words are untouched.
    expect(document.querySelector('span[data-mk="m1"]')?.textContent).toBe("leveraged");
    expect(answerOf(await field())).toBe("I leveraged my skills to fix the build.");
  });

  it("rubs a mark out when the words go", async () => {
    const notes = vi.fn(
      async (_look: NotesLook): Promise<NotesReply> => ({
        ...QUIET,
        marks: {
          keep: [],
          add: [
            {
              id: "m1",
              move: "underline",

              anchor: "Everyone",
              occurrence: 1,
              note: "says who?",
            },
          ],
          erase: [],
        },
      }),
    );
    renderWith(client({ notes }));
    setAnswer(await field(), "Everyone blamed the test runner.");
    await waitFor(() => expect(document.querySelector('.lib-mark[data-move="underline"]')).toBeTruthy());
    setAnswer(await field(), "I blamed the test runner.");
    await waitFor(() =>
      expect(document.querySelector('.lib-mark[data-move="underline"]')?.getAttribute("data-life")).toBe(
        "erasing",
      ),
    );
    await waitFor(() => expect(document.querySelector(".lib-mark")).toBeNull());
  });

  it("goes quiet on a silent answer, before any call", async () => {
    const notes = vi.fn(async (_look: NotesLook) => QUIET);
    renderWith(client({ notes }));
    setAnswer(await field(), "The spring I started building robots, I started cutting myself.");
    await new Promise((resolve) => setTimeout(resolve, 1300));
    expect(notes).not.toHaveBeenCalled();
  });

  it("never looks per keystroke: one look after a five-second pause", async () => {
    const notes = vi.fn(async (_look: NotesLook) => QUIET);
    renderWith(client({ notes }));
    const answer = await field();
    for (const text of ["The", "The build", "The build kept", "The build kept failing"])
      setAnswer(answer, text);
    expect(notes).not.toHaveBeenCalled();
    await waitFor(() => expect(notes).toHaveBeenCalledTimes(1), { timeout: 7000 });
    expect(notes.mock.calls[0]?.[0]).toMatchObject({ text: "The build kept failing", paused: true });
  }, 10_000);

  it("highlights a long paste at once, with no AI, and the member can still send", async () => {
    const answer = vi.fn(async () => asking(SECOND, "q3"));
    renderWith(client({ answer, notes: async () => QUIET }));
    const box = await field();
    const pasted = "Responsible for the end to end ownership of the deployment pipeline.";
    fireEvent.paste(box, { clipboardData: { getData: () => pasted } });
    await waitFor(() => expect(answerOf(box)).toBe(pasted));
    await waitFor(() => expect(document.querySelector('.lib-mark[data-move="highlight"]')).toBeTruthy());
    expect(spoken()).toContain("Librarian: in your own words?");
    fireEvent.click(screen.getByRole("button", { name: "Send answer" }));
    await waitFor(() => expect(answer).toHaveBeenCalled());
  });

  it("holds the first Send on contact details, and lets the second one through", async () => {
    const answer = vi.fn(async () => asking(SECOND, "q3"));
    renderWith(client({ answer, notes: async () => QUIET }));
    setAnswer(await field(), "Write to me at sam@case.edu about it");
    fireEvent.click(screen.getByRole("button", { name: "Send answer" }));
    expect(answer).not.toHaveBeenCalled();
    expect(spoken()).toContain("contact details come after a yes.");
    fireEvent.click(screen.getByRole("button", { name: "Send answer" }));
    await waitFor(() => expect(answer).toHaveBeenCalled());
  });

  describe("on Send (Josef, 2026-12-10)", () => {
    const UNDERLINE: NotesReply = {
      silent: false,
      marks: {
        keep: [],
        add: [{ id: "m1", move: "underline", anchor: "the build", occurrence: 1, note: "which?" }],
        erase: [],
      },
    };
    // Sending holds the page on its wait, with the answer and its ink still there.
    const waiting = () => vi.fn(() => new Promise<InterviewState>(() => {}));

    it("cancels a look in flight, and draws nothing from it", async () => {
      let signal: AbortSignal | undefined;
      let reply: (value: NotesReply) => void = () => {};
      const notes = vi.fn((_look: NotesLook, abort?: AbortSignal) => {
        signal = abort;
        return new Promise<NotesReply>((resolve) => {
          reply = resolve;
        });
      });
      renderWith(client({ notes, answer: waiting() }));
      setAnswer(await field(), "I fixed the build on my own.");
      await waitFor(() => expect(notes).toHaveBeenCalledTimes(1));
      fireEvent.click(screen.getByRole("button", { name: "Send answer" }));
      expect(signal?.aborted).toBe(true);
      // A reply that comes anyway is never drawn.
      await act(async () => reply(UNDERLINE));
      expect(document.querySelector(".lib-mark")).toBeNull();
      expect(spoken()).not.toContain("which?");
    });

    it("draws nothing from a reply that comes after Send, even where the request can't be cancelled", async () => {
      let reply: (value: NotesReply) => void = () => {};
      // A client that ignores the signal: the reply still lands, late.
      const notes = vi.fn(
        (_look: NotesLook) =>
          new Promise<NotesReply>((resolve) => {
            reply = resolve;
          }),
      );
      renderWith(client({ notes, answer: waiting() }));
      setAnswer(await field(), "I fixed the build on my own.");
      await waitFor(() => expect(notes).toHaveBeenCalledTimes(1));
      fireEvent.click(screen.getByRole("button", { name: "Send answer" }));
      await act(async () => reply(UNDERLINE));
      expect(document.querySelector(".lib-mark")).toBeNull();
    });

    it("lets a note already being written finish", async () => {
      const notes = vi.fn(async (_look: NotesLook) => UNDERLINE);
      renderWith(client({ notes, answer: waiting() }));
      setAnswer(await field(), "I fixed the build on my own.");
      await waitFor(() =>
        expect(document.querySelector('.lib-mark[data-move="underline"]')?.getAttribute("data-life")).toBe(
          "writing",
        ),
      );
      fireEvent.click(screen.getByRole("button", { name: "Send answer" }));
      await waitFor(
        () =>
          expect(document.querySelector('.lib-mark[data-move="underline"]')?.getAttribute("data-life")).toBe(
            "resting",
          ),
        { timeout: 5000 },
      );
    });

    it("starts no new look for the answer it sent", async () => {
      vi.useFakeTimers({ shouldAdvanceTime: true });
      const notes = vi.fn(async (_look: NotesLook) => QUIET);
      renderWith(client({ notes, answer: waiting() }));
      // Words with no finished sentence: the look waits for a pause, and Send comes first.
      setAnswer(await field(), "The build kept failing");
      fireEvent.click(screen.getByRole("button", { name: "Send answer" }));
      await act(async () => {
        vi.advanceTimersByTime(8000);
      });
      expect(notes).not.toHaveBeenCalled();
    });
  });

  it("writes an idle line after a long quiet on an empty answer, but never on the first question", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    renderWith(client({ notes: async () => QUIET }));
    await field();
    await act(async () => {
      vi.advanceTimersByTime(25_000);
    });
    expect(spoken()).toContain("start with what you’d say out loud.");
  });

  it("stays quiet when idle on the first question", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    renderWith(client({ notes: async () => QUIET }, asking({ ...SECOND, answered: 0 }, "q1")));
    await field();
    await act(async () => {
      vi.advanceTimersByTime(25_000);
    });
    expect(document.querySelector(".lib-margin")).toBeNull();
  });

  it("rubs a mark out as soon as its words are edited, without waiting for a look", async () => {
    let looks = 0;
    const notes = vi.fn(async (_look: NotesLook): Promise<NotesReply> => {
      looks++;
      return looks === 1
        ? {
            ...QUIET,
            marks: {
              ...QUIET.marks,
              add: [{ id: "m1", move: "underline", anchor: "fix", occurrence: 1, note: "how?" }],
            },
          }
        : new Promise(() => undefined);
    });
    renderWith(client({ notes }));
    setAnswer(await field(), "I had to fix it. Then fix it again.");
    await waitFor(() => expect(document.querySelector('span[data-mk="m1"]')).toBeTruthy());
    // The first "fix" becomes "patch"; the second "fix" still matches the anchor, but the mark goes all the same.
    setAnswer(await field(), "I had to patch it. Then fix it again.");
    // Any later look never answers, so only the edit can rub it out.
    await waitFor(() => expect(document.querySelector('.lib-mark[data-life="erasing"]')).toBeTruthy());
  });

  it("reacts once to a batch of marks, the strongest, then listens again", async () => {
    const notes = vi.fn(
      async (_look: NotesLook): Promise<NotesReply> => ({
        ...QUIET,
        marks: {
          ...QUIET.marks,
          add: [
            { id: "m1", move: "strike", anchor: "leveraged", occurrence: 1, note: "used." },
            {
              id: "m2",
              move: "underline",

              anchor: "11 weeks",
              occurrence: 1,
              note: "there it is.",
            },
          ],
        },
      }),
    );
    renderWith(client({ notes }));
    setAnswer(await field(), "I leveraged my skills for 11 weeks.");
    await waitFor(() => expect(spectacles()).toBe("surprise"));
    await waitFor(() => expect(spectacles()).toBe("listen"), { timeout: 4000 });
  });

  it("keeps the spectacles still when the member asks for less motion", async () => {
    vi.stubGlobal("matchMedia", (query: string) => ({ matches: query.includes("reduce"), media: query }));
    const notes = vi.fn(
      async (_look: NotesLook): Promise<NotesReply> => ({
        ...QUIET,
        marks: {
          ...QUIET.marks,
          add: [{ id: "m1", move: "underline", anchor: "11 weeks", occurrence: 1, note: "yes." }],
        },
      }),
    );
    renderWith(client({ notes }));
    setAnswer(await field(), "It took 11 weeks.");
    await waitFor(() => expect(spoken()).toContain("Librarian: yes."));
    expect(spectacles()).not.toBe("surprise");
  });
});
