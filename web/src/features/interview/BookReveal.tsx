import { type CSSProperties, type ReactNode, useEffect, useRef, useState } from "react";
import { ArtImage } from "../../ui/art/ArtImage";
import { artFor, BOOK_ARTS, type BookArt, coverInk, randomArt } from "../../ui/art/bookArt";
import { Book3D, type Book3DHandle } from "../book/studio/Book3D";
import { StudioPanel } from "../book/studio/DesignStudio";
import { ErrorMessage, Frame } from "./InterviewFrame";
import type { TitleOption } from "./interviewClient";
import { reducedMotion } from "./librarian/pen";
import type { OpeningFrom } from "./RevealParts";
import "./BookReveal.css";

// The end of the interview (StartRevealOne and StartStudio, approved by Josef 2026-12-07): one watercolour book flies
// in on a dot halo in its cover's colour and floats; beside it "Here is your book.", the three titles, the way into
// the Design studio, and Open my book. If the inside isn't written yet, the book holds on its cover until it is. Then
// it opens, with the app's one opening, into the review. It is one book element the whole way.

export type RevealStage = "choosing" | "waiting" | "review";

/** The page fades in beside the book once it has moved to its place. */
const PAGE_IN_MS = 600;
/** The waiting line along the button's foot: it fills against the time a book usually takes, and never quite fills
 *  until the book is there (the API reports no chapter-by-chapter progress). */
const TYPICAL_WRITE_MS = 25_000;
const FILL_BEFORE_OPEN_MS = 300;
/** The opening's run (the review's OPEN_MS, with its margin); after it the open book is just the book. */
const OPENING_MS = 1050;

// The fan on Edit design: other covers, in four colours, never the one the book wears.
const FAN = ["watercolor/lighthouse-dusk", "watercolor/autumn", "watercolor/forest", "watercolor/blossom"];
const FAN_SPARE = ["watercolor/lake", "watercolor/tulip"];

type Kept = { title?: string; design?: string; revealed?: boolean };

function kept(interviewId: string): Kept {
  try {
    return JSON.parse(sessionStorage.getItem(`trove_reveal:${interviewId}`) ?? "{}") as Kept;
  } catch {
    return {};
  }
}

function keep(interviewId: string, value: Kept) {
  try {
    sessionStorage.setItem(`trove_reveal:${interviewId}`, JSON.stringify({ ...kept(interviewId), ...value }));
  } catch {
    // Without storage a refresh shows a new random cover; nothing else depends on it.
  }
}

const artById = (id: string | null | undefined) => (id ? BOOK_ARTS.find((art) => art.id === id) : undefined);

function Fan({ wearing, title, author }: { wearing: string; title: string; author: string }) {
  const shown = [...FAN.filter((id) => id !== wearing), ...FAN_SPARE].slice(0, 4);
  return (
    <span className="br1-fan" aria-hidden="true">
      {shown.map((id) => {
        const art = artById(id) ?? artFor(id);
        return (
          <span key={id} className="br1-fb">
            <span className="book">
              <span className="book-cover" style={coverInk(art)}>
                <ArtImage className="book-art" src={art.cover} />
                <span className="book-title">{title}</span>
                <span className="book-author">{author}</span>
              </span>
            </span>
          </span>
        );
      })}
    </span>
  );
}

function PenIcon() {
  return (
    <svg
      width="18"
      height="18"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2.4"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M4 20l1.2-4.6L15.8 4.8a2 2 0 012.8 0l.6.6a2 2 0 010 2.8L8.6 18.8z" />
      <path d="M13.6 7l3.4 3.4" />
    </svg>
  );
}

function Tick() {
  return (
    <svg
      width="12"
      height="12"
      viewBox="0 0 16 16"
      fill="none"
      stroke="currentColor"
      strokeWidth="2.8"
      aria-hidden="true"
    >
      <path d="M3 8.5l3.5 3.5L13 4.5" />
    </svg>
  );
}

/** The line along Open my book's foot while the inside is written. */
function useWaitingFill(waiting: boolean, done: boolean): number {
  const [fill, setFill] = useState(0);
  useEffect(() => {
    if (!waiting) return;
    const began = Date.now();
    const tick = setInterval(() => {
      setFill(0.92 * (1 - Math.exp(-(Date.now() - began) / TYPICAL_WRITE_MS)));
    }, 250);
    return () => clearInterval(tick);
  }, [waiting]);
  useEffect(() => {
    if (done && waiting) setFill(1);
  }, [done, waiting]);
  return fill;
}

export function BookReveal({
  interviewId,
  stage,
  titles,
  author,
  chosenTitle,
  design,
  insideReady,
  error,
  onOpen,
  review,
}: {
  /** The book's one inside is already written, so Open my book opens at once, with no hold. */
  insideReady?: boolean;
  interviewId: string;
  stage: RevealStage;
  titles: TitleOption[];
  author: string;
  /** The title already chosen (waiting, or a refresh mid-write): its id. */
  chosenTitle?: string | null;
  /** The design already chosen (a refresh mid-write, or the book's own once it is made). */
  design?: string | null;
  error: string | null;
  /** Open my book: choose this title, with this design. */
  onOpen: (titleId: string, design: string) => void;
  /** The review, once the book opens: given the art, where the opening starts, and whether it is still opening. */
  review: (art: BookArt, from: OpeningFrom | null, opening: boolean) => ReactNode;
}) {
  const [memory] = useState(() => kept(interviewId));
  const [titleId, setTitleId] = useState(
    () => chosenTitle ?? titles.find((option) => option.title === memory.title)?.id ?? titles[0]?.id ?? "0",
  );
  // The first cover is a watercolour chosen at random (Josef); kept for a refresh, so the book doesn't change.
  const [art, setArt] = useState<BookArt>(() => artById(design) ?? artById(memory.design) ?? randomArt());
  useEffect(() => keep(interviewId, { design: art.id }), [interviewId, art.id]);
  const title = titles.find((option) => option.id === titleId)?.title ?? titles[0]?.title ?? "";

  // The arrival plays once per interview; a refresh shows the book already in its place.
  const [arrive] = useState(() => stage === "choosing" && !memory.revealed);
  const [arrived, setArrived] = useState(!arrive);
  // The page beside the book, or the studio.
  const [studio, setStudio] = useState<BookArt | null>(null);
  // Out of the studio, the keyboard goes back to Edit design.
  const edit = useRef<HTMLButtonElement>(null);
  const backToEdit = useRef(false);
  useEffect(() => {
    if (studio || !backToEdit.current) return;
    backToEdit.current = false;
    edit.current?.focus({ preventScroll: true });
  }, [studio]);
  const [pressed, setPressed] = useState(stage === "waiting");
  // Pressed with the inside written, the book opens at once: the titles don't grey out and the line doesn't fill.
  const waiting = (pressed && !insideReady) || stage === "waiting";
  // Open my book refused (the write failed to start): the button is free again, with the reason beside it.
  useEffect(() => {
    if (error && stage === "choosing") setPressed(false);
  }, [error, stage]);

  // ---------- Opening: the float eases to rest, and the review's opening takes over in the same place and size ----------
  const book = useRef<Book3DHandle>(null);
  const [openFrom, setOpenFrom] = useState<OpeningFrom | null | undefined>(undefined);
  const fill = useWaitingFill(waiting, stage === "review");
  const opening = useRef(false);
  const [leaving, setLeaving] = useState(false);
  useEffect(() => {
    if (stage !== "review" || opening.current) return;
    opening.current = true;
    let live = true;
    // A book that waited fills its line first; one that was ready opens at once.
    const pause = waiting && !reducedMotion() ? FILL_BEFORE_OPEN_MS : 0;
    setTimeout(async () => {
      setLeaving(true);
      // Reduced motion: no settling, but the page still fades rather than vanishing.
      if (reducedMotion()) await new Promise((resolve) => setTimeout(resolve, 200));
      const box = (await book.current?.settle()) ?? null;
      if (live) setOpenFrom(box ? { x: box.x, y: box.y, width: box.width, height: box.height } : null);
    }, pause);
    return () => {
      live = false;
    };
  }, [stage, waiting]);
  const [opened, setOpened] = useState(false);
  useEffect(() => {
    if (openFrom === undefined) return;
    const done = setTimeout(() => setOpened(true), OPENING_MS);
    return () => clearTimeout(done);
  }, [openFrom]);
  // A remount (StrictMode) mustn't leave the opening half-started.
  useEffect(
    () => () => {
      opening.current = false;
    },
    [],
  );

  if (stage === "review" && openFrom !== undefined) {
    return (
      // The review has no line above it (StartRevealOne frame 5): the book opens and is the screen.
      <Frame line={false} say="Your book" canLeave={false}>
        <div className="br1-review">{review(art, openFrom, !opened)}</div>
      </Frame>
    );
  }

  const place = !arrived ? "centre" : studio ? "studio" : "page";
  function closeStudio() {
    backToEdit.current = true;
    setStudio(null);
  }
  return (
    <Frame line={false} say="Here is your book." canLeave={false}>
      <div className="br1" data-place={place} data-leaving={leaving || undefined}>
        <div className="br1-stage">
          <Book3D
            ref={book}
            art={studio ?? art}
            title={title}
            author={author}
            place={place}
            // Only a new design paints itself in; going back to the one the book wore just shows it.
            paint={Boolean(studio)}
            arrive={arrive}
            onArrived={() => {
              keep(interviewId, { revealed: true });
              setArrived(true);
            }}
          />
        </div>
        {arrived && !studio && (
          <section className="br1-side" style={{ "--page-in": `${PAGE_IN_MS}ms` } as CSSProperties}>
            <div className="br1-head">
              {waiting ? (
                <h1 className="br1-say br1-wait">The Librarian is finishing your book…</h1>
              ) : (
                <>
                  <span className="br1-eye">The Librarian</span>
                  <h1 className="br1-say">Here is your book.</h1>
                </>
              )}
            </div>
            <fieldset className="br1-titles" disabled={waiting}>
              <legend className="br1-label">Title</legend>
              {titles.map((option) => (
                <label key={option.id} className="br1-title">
                  <input
                    type="radio"
                    name="br1-title"
                    value={option.id}
                    checked={option.id === titleId}
                    onChange={() => {
                      setTitleId(option.id);
                      keep(interviewId, { title: option.title });
                    }}
                  />
                  <span className="br1-check" aria-hidden="true">
                    <Tick />
                  </span>
                  {option.title}
                </label>
              ))}
            </fieldset>
            <div className="br1-cover" data-away={waiting || undefined}>
              <div>
                <span className="br1-label">Cover</span>
                <button
                  ref={edit}
                  type="button"
                  className="br1-edit"
                  disabled={waiting}
                  onClick={() => setStudio(art)}
                >
                  <Fan wearing={art.id} title={title} author={author} />
                  <b>
                    Edit design
                    <PenIcon />
                  </b>
                </button>
              </div>
            </div>
            <ErrorMessage message={error} />
            <div className="br1-go">
              <button
                type="button"
                className="button button-primary br1-open"
                data-waiting={waiting || undefined}
                aria-busy={waiting || undefined}
                style={{ "--fill": fill } as CSSProperties}
                onClick={() => {
                  if (waiting || pressed) return;
                  setPressed(true);
                  keep(interviewId, { title });
                  onOpen(titleId, art.id);
                }}
              >
                Open my book
              </button>
            </div>
          </section>
        )}
        {arrived && studio && (
          <div className="br1-studio">
            <StudioPanel
              trying={studio}
              title={title}
              author={author}
              backLabel="Back to your book"
              onTry={setStudio}
              onUse={() => {
                setArt(studio);
                closeStudio();
              }}
              onBack={closeStudio}
            />
          </div>
        )}
      </div>
    </Frame>
  );
}
