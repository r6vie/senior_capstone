import { type CSSProperties, type ReactNode, useCallback, useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { readAndRemember, recall } from "../../api/remember";
import { artFor } from "../../ui/art/bookArt";
import { Button } from "../../ui/Button";
import { PageLoading } from "../../ui/Loading";
import { LibrarianRig } from "../../ui/rig";
import { usePageTitle } from "../../ui/usePageTitle";
import { Settings } from "../account/Settings";
import { forgetOwnBook, loadOwnBook } from "../discovery/bookPreload";
import { handOverAnswer } from "../interview/answerHandOff";
import { apiInterviewClient } from "../interview/apiInterviewClient";
import { droppedSentence } from "../interview/InterviewPage";
import type { BookStage, InterviewClient, LastRound, MyBook } from "../interview/interviewClient";
import { LeftoverWords } from "../interview/LeftoverWords";
import { OwnBook } from "./OwnBook";
import { DesignStudio } from "./studio/DesignStudio";
import "./MyBookPage.css";

// The member's own page (My book D2, approved by Josef 2026-11-23): the shelf's open book, opened to its author and
// edited where it is; a switch for being on the shelf; the Librarian underneath with the next step. No numbers of any
// kind, and no Save or Cancel: every word saves as it's typed.

const LOOK_AGAIN_MS = 4000;
const MIN_CHAPTERS = 3;

/** Before there is a book (board MyBookNoBook, approved by Josef 2026-12-08): the checkout gate's Librarian, set in a
 *  box like Settings' so the page isn't empty. The words are its own, so the spectacles sit over them. */
type NoBookWords = { line?: string; sentence: string; action?: string; busy?: boolean };
const NOT_STARTED: NoBookWords = {
  line: "Your book isn’t written yet.",
  sentence: "About ten minutes with me. Nobody sees it until you put it on the shelf.",
  action: "Start the interview",
};
const NO_BOOK_YET: Partial<Record<BookStage, NoBookWords>> = {
  // No Librarian line while the titles are found (Josef, 2026-12-07): only that the answers are safe.
  writingTitles: { sentence: "Everything you’ve said is saved.", busy: true },
  writingBook: { line: "I’m writing your book.", sentence: "Everything you’ve said is saved.", busy: true },
  titles: {
    line: "Your three titles are ready.",
    sentence: "Pick one and I’ll write your book.",
    action: "See your titles",
  },
  interviewing: {
    line: "Your interview is in progress.",
    sentence: "Everything you’ve said so far is saved.",
    action: "Continue the interview",
  },
};

function NoBookYet({ stage }: { stage: BookStage }) {
  const say = NO_BOOK_YET[stage] ?? NOT_STARTED;
  return (
    <div className="mb-nb" aria-busy={say.busy ? true : undefined}>
      <span className="mb-nb-mark">
        <LibrarianRig expression={say.busy ? "write" : "curious"} label="The Librarian" floor />
      </span>
      <p className="mb-nb-name">The Librarian</p>
      {say.line && <h2 className="mb-nb-say">{say.line}</h2>}
      <p className="mb-nb-why">{say.sentence}</p>
      {say.action && (
        <Link to="/interview" className="button button-primary">
          {say.action}
        </Link>
      )}
    </div>
  );
}

/** On the shelf, as a switch: turning it off takes the book off the shelf, and on puts it back. */
function PencilIcon() {
  return (
    <svg viewBox="0 0 20 20" width="16" height="16" aria-hidden="true" fill="none" stroke="currentColor">
      <path d="M3 17l1-4L14 3l3 3L7 16l-4 1z" strokeWidth="2" strokeLinejoin="round" />
      <path d="M12 5l3 3" strokeWidth="2" />
    </svg>
  );
}

function ShelfSwitch({
  on,
  busy,
  onChange,
}: {
  on: boolean;
  busy: boolean;
  onChange: (on: boolean) => void;
}) {
  return (
    <button
      type="button"
      role="switch"
      className="mb-switch"
      aria-checked={on}
      aria-busy={busy || undefined}
      // Never disabled, so the keyboard stays on it: presses while one is saving are queued, the latest winning.
      onClick={() => onChange(!on)}
    >
      <span>On the shelf</span>
      <i aria-hidden="true" />
    </button>
  );
}

/** The Librarian's next question, and a page to answer it on. `question` is null while it is being drawn. */
export type Ask = {
  question: string | null;
  answer: (text: string) => Promise<"saved" | "stale">;
};

/** What is on the pad, kept by the page so the words outlast anything that takes the block away (the Design studio),
 *  and why the last answer didn't go, when it didn't. */
export type Pad = { text: string; onText: (text: string) => void; problem: string | null };

/** The writing pad under the question: the caret already there, and Answer inside it, bottom right. Answer goes on to
 *  the interview at once, where the usual wait shows while the answer and the following question are written. */
function AnswerPad({ ask, pad }: { ask: Ask; pad: Pad }) {
  const navigate = useNavigate();
  const field = useRef<HTMLTextAreaElement>(null);
  // An answer that came back unsent: the pad and its reason in view, the keyboard in the words. Once, on arrival.
  const cameBack = useRef(Boolean(pad.problem));
  useEffect(() => {
    if (!cameBack.current) return;
    cameBack.current = false;
    field.current?.focus({ preventScroll: true });
    field.current?.closest(".mb-lib")?.scrollIntoView?.({ block: "center" });
  }, []);
  function send() {
    const words = pad.text.trim();
    if (!words) {
      field.current?.focus();
      return;
    }
    if (ask.question === null) return;
    handOverAnswer(words, ask.answer(words));
    navigate("/interview", { state: { answered: true } });
  }
  return (
    <>
      <div className="mb-pad" data-empty={pad.text ? undefined : true}>
        <span className="mb-pad-caret" aria-hidden="true" />
        <textarea
          ref={field}
          className="mb-pad-text"
          aria-label="Your answer"
          placeholder="Start typing your answer"
          rows={2}
          value={pad.text}
          onChange={(event) => pad.onText(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && (event.metaKey || event.ctrlKey)) send();
          }}
        />
        <Button className="mb-pad-go" onClick={send} disabled={ask.question === null}>
          Answer
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M5 12h13M13 6l6 6-6 6" />
          </svg>
        </Button>
      </div>
      {pad.problem && (
        <p className="message message-error mb-pad-problem" role="alert">
          <span>!</span>
          <span>{pad.problem}</span>
        </p>
      )}
    </>
  );
}

/** The Librarian, one paper block under the book (LibrarianMarkPlaces I, approved by Josef 2026-12-07; its spectacles
 *  and colour from "your book and settings, one page"): the interview's spectacles, the cover's colour rising in dots
 *  from the foot, and either its next question with a page to answer on, or what comes next and the way to it. */
function Librarian({
  line,
  ask,
  pad,
  children,
}: {
  line?: ReactNode;
  ask?: Ask;
  pad?: Pad;
  children?: ReactNode;
}) {
  return (
    <section className="mb-lib" data-asks={ask ? true : undefined} aria-label="The Librarian">
      <span className="mb-lib-tone" aria-hidden="true" />
      {/* The interview's Librarian, alive on its listening loop; still under reduced motion. */}
      <LibrarianRig className="mb-lib-mark" expression="listen" />
      <div className="mb-lib-words">
        <span className="mb-lib-eyebrow">{ask ? "The Librarian asks" : "The Librarian"}</span>
        {ask ? (
          ask.question === null ? (
            // Drawn on the first visit after a round: a few seconds, shown as the line's place in dot tone.
            <p className="mb-lib-line mb-lib-drawing" aria-busy="true">
              <span aria-hidden="true" />
              <span aria-hidden="true" />
            </p>
          ) : (
            <p className="mb-lib-line">{ask.question}</p>
          )
        ) : (
          line && <p className="mb-lib-line">{line}</p>
        )}
      </div>
      {ask && pad ? (
        <AnswerPad ask={ask} pad={pad} />
      ) : (
        children && <div className="mb-lib-go">{children}</div>
      )}
    </section>
  );
}

function NextStep({
  stage,
  ask,
  pad,
  removal,
  onCancelRemoval,
  onRetry,
  retrying,
}: {
  stage: BookStage;
  /** The Librarian's next question, to answer here. */
  ask: Ask | null;
  pad: Pad;
  /** The only open change is a removal the member started. */
  removal: { chapterId: string; title: string } | null;
  onCancelRemoval: () => void;
  onRetry: () => void;
  retrying: boolean;
}) {
  switch (stage) {
    case "draft":
      return (
        <Librarian line="Other members can’t see it until you put it on the shelf.">
          <Link to="/interview" className="button button-primary">
            Review your book
          </Link>
        </Librarian>
      );
    case "adding":
      if (ask) return <Librarian ask={ask} pad={pad} />;
      return (
        <Librarian>
          <Link to="/interview" className="button button-primary">
            Continue adding to your book
          </Link>
        </Librarian>
      );
    case "writing":
      return <Librarian line="I’m writing your changes. Your book on the shelf hasn’t changed." />;
    case "writeFailed":
      return (
        <Librarian line="Your changes couldn’t be written. Your answers are saved.">
          <Button onClick={onRetry} aria-busy={retrying}>
            Try again
          </Button>
        </Librarian>
      );
    case "changesWaiting":
      if (removal) {
        return (
          <Librarian line={`You started removing ${removal.title}.`}>
            <Link to={`/my-book/remove/${removal.chapterId}?finish`} className="button button-primary">
              Finish removing
            </Link>
            <button type="button" className="button button-quiet" onClick={onCancelRemoval}>
              Keep it
            </button>
          </Librarian>
        );
      }
      return (
        <Librarian line="Your book on the shelf hasn’t changed. These changes go live only when you confirm.">
          <Link to="/interview" className="button button-primary">
            Review the proposed changes
          </Link>
        </Librarian>
      );
    default:
      if (ask) return <Librarian ask={ask} pad={pad} />;
      // No round open, so no question yet: a fixed line in its place (Josef, 2026-11-24).
      return (
        <Librarian line="There’s more to your story.">
          <Link to="/interview?add" className="button button-primary">
            Continue with the Librarian
          </Link>
        </Librarian>
      );
  }
}

/** What the page needs before it shows, remembered between visits (api/remember.ts), as is the question last asked. */
type Page = {
  stage: BookStage;
  book: MyBook | null;
  bookId: string | null;
  lastRound: LastRound;
  removal: { chapterId: string; title: string } | null;
};
type Question = Awaited<ReturnType<InterviewClient["nextQuestion"]>>;
const MEMORY = "my-book";
const QUESTION = "my-book-question";

async function readPage(client: InterviewClient): Promise<Page> {
  // All together, so the next step is drawn once, right the first time.
  const [stage, book, lastRound, own] = await Promise.all([
    client.stage(),
    client.myBook(),
    client.lastRound().catch(() => ({ empty: false })),
    loadOwnBook(),
  ]);
  const removal = stage === "changesWaiting" ? await client.openRemoval().catch(() => null) : null;
  return { stage, book, bookId: own?.id ?? null, lastRound, removal };
}

/** Read ahead of the click (app/App.tsx). Not the next question, which can ask the Librarian to write one. */
export function preloadMyBook(): void {
  if (!recall(MEMORY)) readAndRemember(MEMORY, () => readPage(apiInterviewClient)).catch(() => undefined);
}

export function MyBookPage({ client = apiInterviewClient }: { client?: InterviewClient }) {
  usePageTitle("My book");
  // Only the app's own client is remembered: another one is a different book.
  const remembers = client === apiInterviewClient;
  const [before] = useState(() => (remembers ? recall<Page>(MEMORY) : null));
  const [stage, setStage] = useState<BookStage | null>(before?.stage ?? null);
  const [book, setBook] = useState<MyBook | null>(before?.book ?? null);
  // The book's id chooses its cover art (ui/art/bookArt.ts); the interview client's book doesn't carry it.
  const [bookId, setBookId] = useState<string | null>(before?.bookId ?? null);
  const [failed, setFailed] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const [retrying, setRetrying] = useState(false);
  const [removal, setRemoval] = useState<{ chapterId: string; title: string } | null>(
    before?.removal ?? null,
  );
  const [lastRound, setLastRound] = useState<LastRound>(before?.lastRound ?? { empty: false });
  const [ask, setAsk] = useState<Ask | null>(() => {
    const next = before ? recall<NonNullable<Question>>(QUESTION) : null;
    return next
      ? { question: next.question, answer: (text) => client.answerNext(next.questionId, text) }
      : null;
  });
  const [switching, setSwitching] = useState(false);
  // The switch moves at once; the server catches up, and if it refuses, the page shows what's true.
  const [wanted, setWanted] = useState<boolean | null>(null);
  // The latest position asked for, and whether a save is under way: one save at a time, each for the latest ask,
  // so a quick off-then-on ends on the shelf, as the switch shows.
  const latest = useRef<boolean | null>(null);
  const saving = useRef(false);
  const onShelfNow = useRef(false);
  const [designing, setDesigning] = useState(false);
  // Edit puts a field on everything that can be changed; off, the book reads as readers see it.
  const [editing, setEditing] = useState(false);
  // Leaving the picker hands the keyboard back to the brush that opened it.
  const backToPen = useRef(false);
  useEffect(() => {
    if (designing || !backToPen.current) return;
    backToPen.current = false;
    document.querySelector<HTMLElement>(".mb-design button")?.focus({ preventScroll: true });
  }, [designing]);
  const [savingDesign, setSavingDesign] = useState(false);
  const [designProblem, setDesignProblem] = useState<string | null>(null);
  const arrival = useLocation().state as {
    leftAsIs?: boolean;
    unsent?: string;
    unsentProblem?: string;
  } | null;
  const leftAsIs = Boolean(arrival?.leftAsIs);
  // An answer that didn't go comes back from the interview with its words, which stay on the pad.
  const [padText, setPadText] = useState(arrival?.unsent ?? "");
  const [padProblem, setPadProblem] = useState(arrival?.unsentProblem ?? null);
  const pad: Pad = {
    text: padText,
    onText: (text) => {
      setPadText(text);
      setPadProblem(null);
    },
    problem: padProblem,
  };
  const stageNow = useRef<BookStage | null>(before?.stage ?? null);
  const heading = useRef<HTMLHeadingElement>(null);

  const draw = useCallback(async () => {
    const read = remembers ? readAndRemember(QUESTION, () => client.nextQuestion()) : client.nextQuestion();
    const next = await read.catch(() => null);
    setAsk(
      next
        ? {
            question: next.question,
            answer: (text) => client.answerNext(next.questionId, text),
          }
        : null,
    );
  }, [client, remembers]);

  const load = useCallback(async () => {
    setFailed(false);
    try {
      const {
        stage: nextStage,
        book: nextBook,
        bookId: nextId,
        lastRound: nextRound,
        removal: nextRemoval,
      } = await (remembers ? readAndRemember(MEMORY, () => readPage(client)) : readPage(client));
      // On the shelf, or with a round open, the Librarian asks its next question here. It is drawn after the page is
      // up (the first draw after a round takes a few seconds), in its place in the block.
      if (nextStage === "shelf" || nextStage === "adding") {
        setAsk((now) => now ?? { question: null, answer: async () => "stale" });
        void draw();
      } else {
        setAsk(null);
      }
      stageNow.current = nextStage;
      setStage(nextStage);
      setBook(nextBook);
      setBookId(nextId);
      setLastRound(nextRound);
      setRemoval(nextRemoval);
    } catch {
      setFailed(true);
    }
  }, [client, draw, remembers]);

  useEffect(() => {
    load();
  }, [load]);

  // The changes are written in the background, so the page moves on by itself when they're ready.
  useEffect(() => {
    if (stage !== "writing" && stage !== "writingTitles" && stage !== "writingBook") return;
    const timer = setInterval(load, LOOK_AGAIN_MS);
    return () => clearInterval(timer);
  }, [load, stage]);

  // Arriving on the page starts the keyboard at its heading.
  const arrived = Boolean(stage);
  // Back from an answer that didn't go, it starts at the pad instead (AnswerPad).
  const backWithWords = Boolean(arrival?.unsent);
  // Sent for Settings (/settings), the keyboard starts there instead (Settings).
  const forSettings = useLocation().hash === "#settings";
  useEffect(() => {
    if (arrived && !backWithWords && !forSettings) heading.current?.focus({ preventScroll: true });
  }, [arrived, backWithWords, forSettings]);

  async function attempt(call: () => Promise<unknown>, after: () => void) {
    setProblem(null);
    const before = stageNow.current;
    try {
      await call();
      after();
    } catch {
      // Often the server has moved on and the page is what's out of date. Say so only if it isn't.
      await load();
      if (stageNow.current === before) setProblem("That didn’t go through. Try again.");
    }
  }

  const title = (
    <h1 className="mb-title" ref={heading} tabIndex={-1}>
      My book
    </h1>
  );

  if (failed) {
    return (
      <main className="mb-page">
        {title}
        <div className="empty">
          <h3>I couldn’t find your book just now.</h3>
          <p>Nothing you’ve said is lost.</p>
          <div className="mb-empty-act">
            <Button onClick={load}>Try again</Button>
          </div>
        </div>
        <Settings />
      </main>
    );
  }

  if (!stage) {
    return (
      <main className="mb-page" aria-busy="true">
        <PageLoading />
        <h1 className="mb-title">My book</h1>
        <p className="mb-note">Finding your book…</p>
      </main>
    );
  }

  if (!book) {
    return (
      <main className="mb-page mb-nobook">
        {title}
        <div className="mb-one">
          <LeftoverWords />
          <NoBookYet stage={stage} />
          {problem && (
            <p className="message" role="alert">
              {problem}
            </p>
          )}
        </div>
        <Settings />
      </main>
    );
  }

  const onShelf = stage !== "draft";
  const open =
    stage === "adding" || stage === "writing" || stage === "writeFailed" || stage === "changesWaiting";
  const art = bookId ? artFor(bookId, book.design) : null;
  // Saved means live, so the page shows the book as the server now has it.
  const editBook = async (edit: Parameters<InterviewClient["editBook"]>[0]) => {
    setBook(await client.editBook(edit));
  };
  const editChapter = async (chapterId: string, edit: Parameters<InterviewClient["editChapter"]>[1]) => {
    setBook(await client.editChapter(chapterId, edit));
  };

  return (
    <main className="mb-page mb-d2" style={art ? ({ "--lib-floor": art.halo } as CSSProperties) : undefined}>
      <LeftoverWords />
      <div className="mb-top">
        {title}
        <div className="mb-tools">
          {onShelf && (
            <ShelfSwitch
              on={wanted ?? book.status === "on_shelf"}
              busy={switching}
              onChange={async (on) => {
                latest.current = on;
                setWanted(on);
                if (saving.current) return;
                saving.current = true;
                setSwitching(true);
                onShelfNow.current = book.status === "on_shelf";
                while (latest.current !== null && latest.current !== onShelfNow.current) {
                  const target = latest.current;
                  await attempt(
                    async () => {
                      const saved = await (target ? client.putBackOnShelf() : client.takeOffShelf());
                      onShelfNow.current = saved.status === "on_shelf";
                      setBook(saved);
                    },
                    () => undefined,
                  ).catch(() => undefined);
                  // attempt() reloads and says so when a save is refused; then the page shows what's true.
                  if (onShelfNow.current !== target) break;
                }
                latest.current = null;
                saving.current = false;
                setWanted(null);
                setSwitching(false);
              }}
            />
          )}
          {!designing && (
            <button
              type="button"
              className="button button-secondary mb-edit"
              aria-pressed={editing}
              onClick={() => setEditing((was) => !was)}
            >
              {!editing && <PencilIcon />}
              {editing ? "Done" : "Edit"}
            </button>
          )}
        </div>
      </div>
      {designing && art ? (
        <DesignStudio
          current={art}
          title={book.title}
          author={book.authorName}
          busy={savingDesign}
          error={designProblem}
          onUse={async (chosen) => {
            if (chosen.id === art.id) {
              backToPen.current = true;
              setDesigning(false);
              return;
            }
            setSavingDesign(true);
            setDesignProblem(null);
            try {
              setBook(await client.editBook({ design: chosen.id }));
              forgetOwnBook();
              backToPen.current = true;
              setDesigning(false);
            } catch (reason) {
              setDesignProblem(reason instanceof Error ? reason.message : "That didn’t save. Try again.");
            } finally {
              setSavingDesign(false);
            }
          }}
          onBack={() => {
            setDesignProblem(null);
            backToPen.current = true;
            setDesigning(false);
          }}
        />
      ) : (
        <>
          <OwnBook
            book={book}
            art={art}
            editing={editing}
            canRemove={onShelf && !open && book.chapters.length > MIN_CHAPTERS}
            onEditBook={editBook}
            onEditChapter={editChapter}
            onRemove={(chapterId) => attempt(() => client.removeFromShelf(chapterId, null), load)}
            onDesign={() => setDesigning(true)}
          />
          <NextStep
            stage={stage}
            ask={ask}
            pad={pad}
            removal={removal}
            onCancelRemoval={() => attempt(() => client.cancelRemoval(), load)}
            retrying={retrying}
            onRetry={async () => {
              setRetrying(true);
              await attempt(() => client.retryWriting("me"), load);
              setRetrying(false);
            }}
          />
          {leftAsIs && <p className="mb-note">Your book stays as it is.</p>}
          {lastRound.empty && onShelf && !open && (
            <p className="mb-note">
              {lastRound.droppedForNames
                ? droppedSentence(lastRound.droppedWords)
                : "Your last answers didn’t change your book. They’re saved, and the next questions can use them."}
            </p>
          )}
        </>
      )}
      {problem && (
        <p className="message" role="alert">
          {problem}
        </p>
      )}
      <Settings />
    </main>
  );
}
