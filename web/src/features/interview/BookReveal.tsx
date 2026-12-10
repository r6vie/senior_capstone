import { type CSSProperties, type ReactNode, useEffect, useLayoutEffect, useRef, useState } from "react";
import { BOOK_ARTS, type BookArt, randomArt } from "../../ui/art/bookArt";
import { Floor } from "../../ui/Floor";
import { LibrarianRig } from "../../ui/rig";
import { Book3D, type Book3DHandle } from "../book/studio/Book3D";
import { StudioPanel } from "../book/studio/DesignStudio";
import { EndSpectacles } from "./EndOfInterview";
import { ErrorMessage, Frame } from "./InterviewFrame";
import type { TitleOption } from "./interviewClient";
import { reducedMotion } from "./librarian/pen";
import type { OpeningFrom } from "./RevealParts";
import "./BookReveal.css";

// The end of the interview (StartRevealOne, StartStudio, InterviewEnd and RevealPick, approved by Josef 2026-12-07):
// one watercolour book rises in front of the Librarian's spectacles and floats, while the floor of dots eases to its
// cover's colour; beside it "Here is your book.", the three titles and a title of the member's own, Open my book, and
// Edit design, the way into the Design studio. If the inside isn't written yet, the book holds on its cover until it is. Then
// it opens, with the app's one opening, into the review. It is one book element the whole way.

export type RevealStage = "choosing" | "waiting" | "review";

/** The member's own title: the fourth row's id. */
const OWN = "own";
/** The floor turns to the cover's colour over the paint-in, which starts as the book appears (Book3D.tsx). */
const FLOOR_FROM_MS = 120;
// From the interview's end the book rises once its line has faded (EndOfInterview.css, end-out), not under it.
const LINE_OUT_MS = 200;
const FLOOR_EASE_MS = 4000;
/** As long as a title edit on the book may be (books/models.py MAX_BOOK_TITLE). */
const OWN_TITLE_MAX = 60;

/** The page fades in beside the book once it has moved to its place. */
const PAGE_IN_MS = 600;
/** The waiting line along the button's foot: it fills against the time a book usually takes, and never quite fills
 *  until the book is there (the API reports no chapter-by-chapter progress). */
const TYPICAL_WRITE_MS = 25_000;
const FILL_BEFORE_OPEN_MS = 300;
/** The opening's run (the review's OPEN_MS, with its margin); after it the open book is just the book. */
const OPENING_MS = 1050;
/** br1-out, the stacked page's book fading before the review (BookReveal.css). */
const STACKED_OUT_MS = 300;

type Kept = { title?: string; design?: string; revealed?: boolean; own?: string };

// Kept in the browser, not just the tab, under the member and the interview: in a new tab or the next day the reveal
// shows the cover it drew first and, once it has risen, the book already in place (QC round 2, 2026-12-10).
function kept(store: string): Kept {
  try {
    return JSON.parse(localStorage.getItem(`trove_reveal:${store}`) ?? "{}") as Kept;
  } catch {
    return {};
  }
}

function keep(store: string, value: Kept) {
  try {
    localStorage.setItem(`trove_reveal:${store}`, JSON.stringify({ ...kept(store), ...value }));
  } catch {
    // Without storage a refresh shows a new random cover; nothing else depends on it.
  }
}

const artById = (id: string | null | undefined) => (id ? BOOK_ARTS.find((art) => art.id === id) : undefined);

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
    if (!waiting || done) return;
    const began = Date.now();
    const tick = setInterval(() => {
      setFill(0.92 * (1 - Math.exp(-(Date.now() - began) / TYPICAL_WRITE_MS)));
    }, 250);
    return () => clearInterval(tick);
  }, [waiting, done]);
  useEffect(() => {
    if (done && waiting) setFill(1);
  }, [done, waiting]);
  return fill;
}

export function BookReveal({
  interviewId,
  member,
  stage,
  titles,
  author,
  chosenTitle,
  design,
  insideReady,
  fromEnd = false,
  error,
  onOpen,
  review,
}: {
  /** The book's one inside is already written, so Open my book opens at once, with no hold. */
  insideReady?: boolean;
  /** Arriving from the interview's end on this visit: the book rises in front of the centred spectacles. */
  fromEnd?: boolean;
  interviewId: string;
  /** Whose reveal it is: what it keeps in the browser is the member's own. */
  member?: string;
  stage: RevealStage;
  titles: TitleOption[];
  author: string;
  /** The title already chosen (waiting, or a refresh mid-write): its id. */
  chosenTitle?: string | null;
  /** The design already chosen (a refresh mid-write, or the book's own once it is made). */
  design?: string | null;
  error: string | null;
  /** Open my book: choose this title, with this design; or the member's own title, in place of that one. */
  onOpen: (titleId: string, design: string, ownTitle?: string) => void;
  /** The review, once the book opens: given the art, where the opening starts, and whether it is still opening. */
  review: (art: BookArt, from: OpeningFrom | null, opening: boolean) => ReactNode;
}) {
  const store = member ? `${member}:${interviewId}` : interviewId;
  const [memory] = useState(() => kept(store));
  // The member's own title, kept for a refresh like the rest.
  const keptOwn = memory.own ?? "";
  const [titleId, setTitleId] = useState(
    () =>
      chosenTitle ??
      (keptOwn && memory.title === keptOwn
        ? OWN
        : (titles.find((option) => option.title === memory.title)?.id ?? titles[0]?.id ?? "0")),
  );
  // The first cover is a watercolour chosen at random (Josef); kept for a refresh, so the book doesn't change.
  const [art, setArt] = useState<BookArt>(() => artById(design) ?? artById(memory.design) ?? randomArt());
  useEffect(() => keep(store, { design: art.id }), [store, art.id]);
  // A title of the member's own (RevealPick): the cover follows as they type; left empty, the choice falls back to the
  // title chosen before it.
  const [own, setOwn] = useState(keptOwn);
  const [before, setBefore] = useState(titleId === OWN ? (titles[0]?.id ?? "0") : titleId);
  const ownField = useRef<HTMLInputElement>(null);
  // Typing their own, the cover's title changes at once; a fade per key overlapped two titles (QC 12-07).
  const [typing, setTyping] = useState(false);
  const titleOf = (id: string) => titles.find((option) => option.id === id)?.title ?? titles[0]?.title ?? "";
  const ownChosen = titleId === OWN && own.trim() !== "";
  const title = titleId === OWN ? own.trim() || titleOf(before) : titleOf(titleId);
  function chooseOwn() {
    if (titleId !== OWN) setBefore(titleId);
    setTitleId(OWN);
    ownField.current?.focus();
  }

  // The arrival plays once per interview; a refresh shows the book already in its place.
  const [arrive] = useState(() => stage === "choosing" && !memory.revealed);
  const [arrived, setArrived] = useState(!arrive);
  // The floor: ink dots under the arrival, easing to the cover's colour over the paint-in.
  const [coloured, setColoured] = useState(!arrive || reducedMotion());
  const [lookingOn] = useState(() => arrive && fromEnd);
  useEffect(() => {
    if (coloured) return;
    const timer = setTimeout(() => setColoured(true), (lookingOn ? LINE_OUT_MS : 0) + FLOOR_FROM_MS);
    return () => clearTimeout(timer);
  }, [coloured, lookingOn]);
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
  // The page beside the book has gone and the book is coming to rest, ahead of the opening.
  const [leaving, setLeaving] = useState(false);
  // Whether the inside was still unwritten at the press. Kept from that moment: the review that follows doesn't pass
  // insideReady, and reading it live there held a ready book for a beat (QC 12-07).
  const [mustWait, setMustWait] = useState(stage === "waiting");
  // Pressed with the inside written, the book opens at once: the titles don't grey out and the line doesn't fill.
  const waiting = (pressed && mustWait) || stage === "waiting";
  // Open my book refused (the write failed to start): the button is free again, with the reason beside it.
  useEffect(() => {
    if (!error || stage !== "choosing") return;
    setPressed(false);
    setLeaving(false);
    book.current?.release();
  }, [error, stage]);

  // ---------- Opening: the float eases to rest, and the review's opening takes over in the same place and size ----------
  const book = useRef<Book3DHandle>(null);
  const [openFrom, setOpenFrom] = useState<OpeningFrom | null | undefined>(undefined);
  const fill = useWaitingFill(waiting, stage === "review");
  const opening = useRef(false);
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
      // A stacked page has no cover to swing: the book fades out first, even one already at rest from the press.
      const stacked = window.matchMedia?.("(max-width: 1099px)").matches;
      const [box = null] = await Promise.all([
        book.current?.settle(),
        stacked ? new Promise((resolve) => setTimeout(resolve, STACKED_OUT_MS)) : null,
      ]);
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
      <Frame line={false} say="Your book" canLeave={false} appTop>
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
    <Frame line={false} say="Here is your book." canLeave={false} plainTop>
      <Floor
        className="br1-floor"
        halo={coloured ? (studio ?? art).halo : null}
        style={arrive && !arrived ? ({ "--floor-ease": `${FLOOR_EASE_MS}ms` } as CSSProperties) : undefined}
      />
      {/* From the interview's end: the spectacles watch as the book rises in front of them, then fade unseen. */}
      {lookingOn && !arrived && (
        <div className="br1-looking">
          <EndSpectacles expression="watch" line="out" />
          <LandOverSpectacles />
        </div>
      )}
      <div
        className="br1"
        data-place={place}
        data-arrive={arrive || undefined}
        data-rising={(arrive && !arrived) || undefined}
        data-leaving={(leaving && stage !== "waiting") || undefined}
        data-handover={stage === "review" || undefined}
      >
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
            arriveAfter={lookingOn ? LINE_OUT_MS : 0}
            fadeTitle={!typing}
            onArrived={() => {
              keep(store, { revealed: true });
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
                  <span className="br1-eye">
                    <span className="br1-mark">
                      <LibrarianRig expression="listen" />
                    </span>
                    The Librarian
                  </span>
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
                      setTyping(false);
                      setTitleId(option.id);
                      setBefore(option.id);
                      keep(store, { title: option.title });
                    }}
                  />
                  <span className="br1-check" aria-hidden="true">
                    <Tick />
                  </span>
                  {option.title}
                </label>
              ))}
              <label className="br1-title br1-own" data-chosen={titleId === OWN || undefined}>
                <input
                  type="radio"
                  name="br1-title"
                  aria-label="Use my own title"
                  value={OWN}
                  checked={titleId === OWN}
                  onChange={chooseOwn}
                />
                <span className="br1-check" aria-hidden="true">
                  <Tick />
                </span>
                <input
                  ref={ownField}
                  type="text"
                  className="br1-own-field"
                  placeholder="My own title"
                  aria-label="My own title"
                  maxLength={OWN_TITLE_MAX}
                  value={own}
                  onFocus={() => titleId !== OWN && chooseOwn()}
                  // Left empty, the tick goes back to the title chosen before, the one the cover shows (QC 12-07).
                  onBlur={() => {
                    if (titleId !== OWN || own.trim()) return;
                    setTitleId(before);
                    keep(store, { title: titleOf(before) });
                  }}
                  onChange={(event) => {
                    setTyping(true);
                    setOwn(event.target.value);
                    keep(store, {
                      own: event.target.value,
                      title: event.target.value.trim() || undefined,
                    });
                  }}
                />
              </label>
            </fieldset>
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
                  setMustWait(!insideReady);
                  // The inside is written, so the book is about to open: it answers the press at once, the page going and
                  // the book turning to face them, rather than waiting on the title to be saved (QC, 2026-12-10).
                  if (insideReady) {
                    setLeaving(true);
                    void book.current?.settle();
                  }
                  keep(store, { title });
                  if (ownChosen) onOpen(before, art.id, own.trim());
                  else onOpen(titleId === OWN ? before : titleId, art.id);
                }}
              >
                Open my book
              </button>
              <button
                ref={edit}
                type="button"
                className="button button-secondary br1-edit"
                disabled={waiting}
                onClick={() => setStudio(art)}
              >
                Edit design
                <PenIcon />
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

/** The book lands centred on the spectacles, wherever the page puts its stage: on a phone the stage sits high and the
 * spectacles lower, and the lenses showed under the landing book (QC 12-07). Rendered before the stage, so the shift
 * is in place before the book first measures where it stands; gone with the spectacles, so the book then eases from
 * the shifted place to its own. */
function LandOverSpectacles() {
  useLayoutEffect(() => {
    // Found in the page, not by ref: the stage comes later in the tree, and its ref isn't attached yet.
    const element = document.querySelector<HTMLElement>(".br1-stage");
    const mark = document.querySelector(".br1-looking .end-mark")?.getBoundingClientRect();
    if (!element || !mark || reducedMotion()) return;
    const box = element.getBoundingClientRect();
    const lift = mark.top + mark.height / 2 - (box.top + box.height / 2);
    element.style.transform = `translateY(${Math.round(lift)}px)`;
    return () => {
      element.style.transform = "";
    };
  }, []);
  return null;
}
