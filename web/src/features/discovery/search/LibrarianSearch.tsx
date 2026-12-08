import {
  type CSSProperties,
  type RefObject,
  useCallback,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { createPortal } from "react-dom";
import { artFor, loadArt } from "../../../ui/art/bookArt";
import { Spectacles } from "../../../ui/Spectacles";
import { useNarrow } from "../../../ui/useNarrow";
import { reducedMotion } from "../../interview/librarian/pen";
import type { BookCard, BookOrigin } from "../BookReader";
import { BookReader } from "../BookReader";
import { loadBook } from "../bookPreload";
import { rememberSearchSeed } from "../searchSeed";
import type { Pick } from "./contract";
import { BOOK_RATIO, HAND_SIZE, handPlace, type Place, shelfPlace, shifted, standing } from "./hand";
import { spring } from "./motion";
import { PickPage } from "./PickPage";
import { Prompt } from "./Prompt";
import { QuestionPanel } from "./QuestionPanel";
import { Stage, type StagedBook, TRAVEL } from "./Stage";
import { forgetCatalog, loadCatalog, useCatalog } from "./useCatalog";
import { ASK_AFTER_MS, useLibrarianSearch } from "./useLibrarianSearch";
import { WheelSearch } from "./WheelSearch";
import "./LibrarianSearch.css";

// Search with the Librarian (docs/design/system.md, "Build handoff: Librarian search"; approved by Josef 2026-12-07).
// The header's own field becomes the search bar and everything else happens under the header: a hand of nine books
// re-ranked by the word match on every key, the Librarian's pick lifting out of it with its page, the one question
// unfolding from the field, and on desktop the hand floating up onto a shelf under the pointer.

const OPEN_MS = 360;
const DEAL_MS = 80;
const PAGE_W = 470;
const PHONE_FRONT_W = 170;
/** The shelf's float, middle book first and the rest 30ms apart (system.md, "Hover: onto the shelf"). */
const SHELF_MS = 460;
/** The pointer may stray this far above the shelf's books before they settle back into the hand. */
const SHELF_MARGIN = 48;
/** A pick lands on its spring; another pick swaps in on the same one. */
const PICK_MS = 520;
/** Once the new front book lands, the old page fades this long before the new one slides out. */
const PAGE_FADE_MS = 120;
/** Past the hour's Librarian calls (a default until Josef decides the wording). */
const RESTING_LINE = "I’ll be back in a few minutes. The books still move as you type.";
/** Round 2 (wide screens): the Librarian is asked on Enter or after 1s with no key. */
const ROUND_2_ASK_MS = 1000;

type Size = { width: number; height: number };
/** `chapter`: the quoted chapter, where the reader opens. */
type Opened = { card: BookCard; origin: BookOrigin; chapter?: string };
/** The page on screen: during a swap the old one stays until the new front book lands, then fades. */
type ShownPage = { card: BookCard; key: string; leaving?: boolean; swapped?: boolean };

function Magnifier() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <circle cx="11" cy="11" r="7" />
      <path d="m20 20-3.5-3.5" />
    </svg>
  );
}

function originOf(element: HTMLElement): BookOrigin {
  const box = (element.closest(".sh-book") ?? element).getBoundingClientRect();
  return { x: box.x, y: box.y, width: box.width, height: box.height };
}

/** The hand: books an answer favours, then the word match, then the shelf, nine at most. */
export function rankHand(catalog: BookCard[], matched: string[], favoured: string[]): BookCard[] {
  const byId = new Map(catalog.map((book) => [book.id, book]));
  const order = [...favoured, ...matched, ...catalog.map((book) => book.id)];
  const seen = new Set<string>();
  const hand: BookCard[] = [];
  for (const id of order) {
    const book = byId.get(id);
    if (!book || seen.has(id)) continue;
    seen.add(id);
    hand.push(book);
    if (hand.length === HAND_SIZE) break;
  }
  return hand;
}

export function LibrarianSearch({
  triggerRef,
  open,
  onOpenChange,
  startQuery,
}: {
  triggerRef: RefObject<HTMLInputElement | null>;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  startQuery?: string;
}) {
  const narrow = useNarrow();
  // Round 2 on a wide screen asks the Librarian on Enter or a 1s pause (system.md, round 2, 1.4).
  const search = useLibrarianSearch({ askAfter: narrow ? ASK_AFTER_MS : ROUND_2_ASK_MS });
  const fieldMark = useRef<HTMLSpanElement>(null);
  const catalog = useCatalog(open);
  const field = useRef<HTMLLabelElement>(null);
  const layer = useRef<HTMLDivElement>(null);
  const from = useRef<DOMRect | null>(null);
  const [size, setSize] = useState<Size>({ width: 0, height: 0 });
  const [keyboard, setKeyboard] = useState(0);
  const [hovering, setHovering] = useState(false);
  const [active, setActive] = useState(0);
  const [opened, setOpened] = useState<Opened | null>(null);
  const leaveTimer = useRef<ReturnType<typeof setTimeout>>(undefined);
  const settledAt = useRef(0);
  const [shownPage, setShownPage] = useState<ShownPage | null>(null);
  const shownPageRef = useRef<ShownPage | null>(null);
  shownPageRef.current = shownPage;
  const pageTimers = useRef<ReturnType<typeof setTimeout>[]>([]);
  const [clipped, setClipped] = useState(false);
  const { setText } = search;

  // The shelf is read while the browser is idle, so the hand is dealt the moment search opens.
  useEffect(() => {
    const idle = window.requestIdleCallback ?? ((run: () => void) => window.setTimeout(run, 1500));
    const cancel = window.cancelIdleCallback ?? window.clearTimeout;
    const handle = idle(() => void loadCatalog().catch(() => undefined));
    return () => cancel(handle);
  }, []);

  // Back from joining through the search's Join panel: the words they typed before joining.
  useEffect(() => {
    if (startQuery) setText(startQuery);
  }, [startQuery, setText]);

  const close = useCallback(() => {
    onOpenChange(false);
    setHovering(false);
    setActive(0);
    forgetCatalog();
    triggerRef.current?.blur();
  }, [onOpenChange, triggerRef]);

  function openSearch() {
    if (open) return;
    from.current = field.current?.getBoundingClientRect() ?? null;
    onOpenChange(true);
  }

  // The field grows from where it was to its open place (360ms, the app's travel curve).
  useLayoutEffect(() => {
    const element = field.current;
    const before = from.current;
    from.current = null;
    if (!open || !element || !before || reducedMotion()) return;
    const after = element.getBoundingClientRect();
    if (!after.width) return;
    element.animate(
      [
        { transform: `translateX(${before.left - after.left}px)`, width: `${before.width}px` },
        { transform: "none", width: `${after.width}px` },
      ],
      { duration: OPEN_MS, easing: TRAVEL },
    );
  }, [open]);

  // The stage is everything under the header.
  useLayoutEffect(() => {
    if (!open) return;
    const element = layer.current;
    if (!element) return;
    const measure = () => setSize({ width: element.clientWidth, height: element.clientHeight });
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(element);
    return () => observer.disconnect();
  }, [open]);

  // A phone's keyboard: the hand keeps its size and rises so the front book stays whole above it.
  useEffect(() => {
    const viewport = window.visualViewport;
    if (!open || !viewport) return;
    const update = () => setKeyboard(Math.max(0, window.innerHeight - viewport.height - viewport.offsetTop));
    update();
    viewport.addEventListener("resize", update);
    return () => viewport.removeEventListener("resize", update);
  }, [open]);

  // Esc closes search (the question's panel takes Esc first while it is open).
  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !event.defaultPrevented && !opened) {
        event.preventDefault();
        close();
      }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open, close, opened]);

  const hand = useMemo(
    () => rankHand(catalog, search.matched, search.favoured),
    [catalog, search.matched, search.favoured],
  );
  const picks = search.phase === "answer" ? search.picks : [];
  const byId = useMemo(() => new Map(catalog.map((book) => [book.id, book])), [catalog]);
  const pickedBooks = picks.map((pick) => byId.get(pick.book_id)).filter((book): book is BookCard => !!book);
  // With picks, the line runs picks first, then the rest of the hand: a phone's swipe and the shelf both follow it.
  const line = useMemo(() => {
    const ids = new Set(pickedBooks.map((book) => book.id));
    return [...pickedBooks, ...hand.filter((book) => !ids.has(book.id))].slice(0, HAND_SIZE);
  }, [pickedBooks, hand]);

  // A new answer starts on the first pick.
  // biome-ignore lint/correctness/useExhaustiveDependencies: each new set of picks
  useEffect(() => setActive(0), [picks.length === 0, search.picks[0]?.book_id]);

  const width = narrow ? 196 : 300;
  const layout = arrange({
    narrow,
    size,
    keyboard,
    width,
    hand,
    line,
    picks: pickedBooks.length,
    active,
    hovering: hovering && !narrow,
    // The question and "nothing fits" both wait over the hand, toned.
    question: search.phase === "question" || search.phase === "nothing",
  });

  function openBook(card: BookCard, element: HTMLElement) {
    loadBook(card.id);
    loadArt(artFor(card.id, card.design));
    // A checkout started from here hands the Librarian the member's own search words for "Help me write it".
    rememberSearchSeed(card.id, search.text.trim());
    // The reader opens at the chapter the page quoted, closing the loop from quote to book (QC 2026-12-07).
    setOpened({ card, origin: originOf(element), chapter: pickFor(card)?.chapter_id ?? undefined });
  }

  const pickFor = (card: BookCard | undefined): Pick | null =>
    (card && picks.find((pick) => pick.book_id === card.id)) || null;
  const pageCard = layout.page ? line[layout.page.index] : undefined;
  const pageKey = pageCard ? `${pageCard.id}-${layout.mode}` : null;

  // Another pick swaps in (system.md, "The pick"): the books trade places on one spring, then the old page fades
  // and the new one slides out from under the new front book. Anywhere else the page simply follows.
  // biome-ignore lint/correctness/useExhaustiveDependencies: the page changes only when its key does
  useLayoutEffect(() => {
    for (const timer of pageTimers.current) clearTimeout(timer);
    pageTimers.current = [];
    const now = shownPageRef.current;
    if (!pageKey || !pageCard) {
      setShownPage(null);
      return;
    }
    if (now?.key === pageKey) {
      if (now.leaving) setShownPage({ ...now, leaving: false });
      return;
    }
    const swap = now && layout.mode === "pick" && now.key.endsWith("-pick") && !reducedMotion();
    if (!swap) {
      setShownPage({ card: pageCard, key: pageKey });
      return;
    }
    pageTimers.current = [
      setTimeout(() => setShownPage((was) => was && { ...was, leaving: true }), PICK_MS),
      setTimeout(() => setShownPage({ card: pageCard, key: pageKey, swapped: true }), PICK_MS + PAGE_FADE_MS),
    ];
  }, [pageKey]);
  useEffect(() => () => pageTimers.current.forEach(clearTimeout), []);

  // On a phone the field stays one line once there is a token: the typed words clip from the start.
  const narrowTokens = narrow && search.tokens.length > 0;
  // biome-ignore lint/correctness/useExhaustiveDependencies: re-measured as the words, tokens or screen change
  useLayoutEffect(() => {
    const input = triggerRef.current;
    if (!narrowTokens || !input) {
      setClipped(false);
      return;
    }
    setClipped(input.scrollWidth > input.clientWidth + 1);
    // Once the ellipsis is in, the field is narrower: the words' end shows, after the token has folded in.
    input.scrollLeft = input.scrollWidth;
    const frame = requestAnimationFrame(() => {
      input.scrollLeft = input.scrollWidth;
    });
    return () => cancelAnimationFrame(frame);
  }, [narrowTokens, search.text, search.tokens, size.width, triggerRef, clipped]);

  // Threads show once a word is complete (a space, or after the Librarian has been asked), never mid-word. They
  // step aside while the Librarian speaks: they fade out (120ms) on Enter or the pause, and for the question or
  // "nothing fits", and come back on the next key (round 2, calls, 2).
  const asked = useRef(false);
  if (!search.text.trim() && !search.tokens.length) asked.current = false;
  else if (search.phase !== "typing") asked.current = true;
  const chosen = new Set(search.tokens.flatMap((token) => (token.kind === "thread" ? [token.id] : [])));
  const available = open && !picks.length ? search.threads.filter((thread) => !chosen.has(thread.id)) : [];
  const threadsOn =
    available.length > 0 && search.phase === "typing" && (/\s$/.test(search.text) || asked.current);
  // The last threads shown stay drawn while they fade out.
  const lastThreads = useRef(available);
  if (available.length) lastThreads.current = available;
  if (!open) lastThreads.current = [];
  const threads = threadsOn ? available : lastThreads.current;

  const threadsNode =
    threads.length > 0 ? (
      <div className="sh-threads" data-hidden={threadsOn ? undefined : true} inert={!threadsOn}>
        <span className="sh-threads-label">Threads</span>
        {threads.map((thread) => (
          <button
            key={thread.id}
            type="button"
            className="sh-thread"
            onClick={() => search.addThread(thread)}
          >
            {thread.label}
          </button>
        ))}
      </div>
    ) : null;

  const showPrompt = open && !search.text && !search.tokens.length;
  const fieldNode = (
    <label className="search" ref={field} data-open={open || undefined}>
      <Magnifier />
      <span className="search-line" data-one-line={narrowTokens || undefined}>
        {clipped && (
          <span className="sh-clip" aria-hidden="true">
            …
          </span>
        )}
        <input
          ref={triggerRef}
          className="search-input"
          type="search"
          value={search.text}
          readOnly={!open}
          placeholder={open ? "" : "Search books and people"}
          aria-label={open ? "Ask anything" : "Search books and people"}
          aria-keyshortcuts="/"
          autoComplete="off"
          autoCapitalize="none"
          autoCorrect="off"
          enterKeyHint="search"
          onFocus={openSearch}
          onClick={openSearch}
          onChange={(event) => search.setText(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter") {
              event.preventDefault();
              search.submit();
            }
            if (event.key === "Backspace" && !search.text && search.tokens.length)
              search.removeToken(search.tokens.length - 1);
          }}
        />
        {showPrompt && <Prompt />}
        {search.tokens.map((token, index) => {
          const words = token.kind === "answer" && narrow ? token.short : token.label;
          return (
            <span
              className="sh-token"
              key={token.kind === "thread" ? token.id : `${token.question}-${token.label}`}
            >
              <span>{words}</span>
              <button
                type="button"
                aria-label={`Remove “${words}”`}
                onClick={(event) => {
                  event.preventDefault();
                  search.removeToken(index);
                }}
              >
                ×
              </button>
            </span>
          );
        })}
      </span>
      {/* Round 2: where the one pair of spectacles waits while a book without the Librarian's note is up. */}
      {open && !narrow && <span className="sh-field-mark" ref={fieldMark} aria-hidden="true" />}
      {open && narrow && search.phase === "reading" && search.looking && (
        <span className="sh-reading" role="status" aria-label="The Librarian is reading">
          <Spectacles />
          <span className="sh-reading-dots" aria-hidden="true">
            <i />
            <i />
            <i />
          </span>
        </span>
      )}
      {open ? (
        <>
          <span className="search-key search-key-esc" aria-hidden="true">
            Esc
          </span>
          <button
            type="button"
            className="search-close-x"
            aria-label="Close search"
            onClick={(event) => {
              event.preventDefault();
              close();
            }}
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path d="M5 5l14 14M19 5L5 19" />
            </svg>
          </button>
        </>
      ) : (
        <span className="search-key" aria-hidden="true">
          /
        </span>
      )}
    </label>
  );

  const staged: StagedBook[] = layout.books;
  const layerNode = open ? (
    <div
      className="sh-layer"
      ref={layer}
      data-narrow={narrow || undefined}
      data-phase={search.phase}
      onPointerLeave={() => {
        clearTimeout(leaveTimer.current);
        leaveTimer.current = setTimeout(() => {
          leaveTimer.current = undefined;
          setHovering(false);
        }, 240);
      }}
      onPointerMove={(event) => {
        // The layer covers the whole stage; moving off the shelf's band, not off the stage, settles the books back.
        if (!layout.shelf || event.pointerType === "touch") return;
        const top = event.currentTarget.getBoundingClientRect().top;
        if (event.clientY - top < layout.shelf.top) {
          if (!leaveTimer.current)
            leaveTimer.current = setTimeout(() => {
              leaveTimer.current = undefined;
              setHovering(false);
            }, 240);
        } else {
          clearTimeout(leaveTimer.current);
          leaveTimer.current = undefined;
        }
      }}
    >
      <section
        className="sh-hand"
        aria-label="Books"
        onPointerOver={(event) => {
          if (narrow || event.pointerType === "touch") return;
          const book = (event.target as HTMLElement).closest(".sh-book");
          if (!book) return;
          clearTimeout(leaveTimer.current);
          leaveTimer.current = undefined;
          setHovering(true);
          // While the shelf is still moving, books slide under a still pointer; only a book the member points at
          // after they land opens.
          if (performance.now() < settledAt.current) return;
          const index = line.findIndex((card) => card.id === (book as HTMLElement).dataset.id);
          if (index >= 0 && index !== active) {
            settledAt.current = performance.now() + SHELF_MS;
            setActive(index);
          }
        }}
        onWheel={(event) => {
          if (!layout.shelf) return;
          const delta = Math.abs(event.deltaX) > Math.abs(event.deltaY) ? event.deltaX : event.deltaY;
          if (Math.abs(delta) < 8) return;
          setActive((now) => Math.max(0, Math.min(line.length - 1, now + Math.sign(delta))));
        }}
        onTouchStart={(event) => {
          const start = event.touches[0]?.clientX ?? 0;
          const element = event.currentTarget;
          const end = (done: TouchEvent) => {
            element.removeEventListener("touchend", end);
            const moved = (done.changedTouches[0]?.clientX ?? start) - start;
            if (Math.abs(moved) > 40 && layout.mode === "pick")
              setActive((now) => Math.max(0, Math.min(line.length - 1, now - Math.sign(moved))));
          };
          element.addEventListener("touchend", end);
        }}
        style={{ "--baseline": `${layout.baseline}px` } as CSSProperties}
      >
        {layout.shelf && <div className="sh-ledge" style={{ bottom: `${layout.shelf.ledge}px` }} />}
        <Stage
          books={staged}
          width={width}
          deal={DEAL_MS}
          label="Books"
          onOpen={(card, element) => {
            const index = line.findIndex((book) => book.id === card.id);
            if (layout.mode !== "hand" && index >= 0 && index !== active) setActive(index);
            else openBook(card, element);
          }}
        />
        {layout.page && shownPage && (
          <div
            className="sh-page-place"
            key={shownPage.key}
            data-leaving={shownPage.leaving || undefined}
            data-swapped={shownPage.swapped || undefined}
            style={
              {
                left: `${layout.page.left}px`,
                ...(layout.page.bottom !== undefined
                  ? { bottom: `${layout.page.bottom}px` }
                  : { top: `${layout.page.top}px` }),
                width: `${layout.page.width}px`,
                minHeight: `${layout.page.height}px`,
              } as CSSProperties
            }
          >
            <PickPage
              card={shownPage.card}
              pick={pickFor(shownPage.card)}
              picks={pickedBooks.length}
              at={Math.min(active, Math.max(0, pickedBooks.length - 1))}
              onShow={setActive}
              onOpen={(element) => openBook(shownPage.card, element)}
            />
          </div>
        )}
        {layout.shelf && (
          <div className="sh-arrows" style={{ bottom: `${layout.shelf.ledge - 60}px` }}>
            <button
              type="button"
              aria-label="Back along the shelf"
              disabled={active === 0}
              onClick={() => setActive((now) => Math.max(0, now - 1))}
            >
              ‹
            </button>
            <button
              type="button"
              aria-label="On along the shelf"
              disabled={active >= line.length - 1}
              onClick={() => setActive((now) => Math.min(line.length - 1, now + 1))}
            >
              ›
            </button>
          </div>
        )}
      </section>
      {search.resting && (
        <p className="sh-resting" role="status">
          <Spectacles />
          <span>{RESTING_LINE}</span>
        </p>
      )}
      {threadsNode}
    </div>
  ) : null;

  // The question, or "nothing fits", unfolds from the field's bottom edge over the header's own foot.
  const questionNode =
    open && search.phase === "nothing" ? (
      <div className="sh-question-place">
        <section className="sh-question sh-nothing" aria-labelledby="sh-nothing-line">
          <p className="sh-question-line" id="sh-nothing-line" role="status">
            <Spectacles />
            <span>{search.heading || "Nothing on the shelf fits that yet."}</span>
          </p>
          {search.tries.length > 0 && (
            <p className="sh-nearby">
              <span className="sh-threads-label">Try</span>
              {search.tries.map((words) => (
                <button
                  key={words}
                  type="button"
                  className="sh-thread"
                  onClick={() => {
                    search.setText(words);
                    triggerRef.current?.focus({ preventScroll: true });
                  }}
                >
                  {words}
                </button>
              ))}
            </p>
          )}
        </section>
      </div>
    ) : open && search.phase === "question" && search.question ? (
      <div className="sh-question-place">
        <QuestionPanel
          key={search.question.question}
          question={search.question}
          onAnswer={(given) => {
            search.answer(given);
            // On a phone or a touch screen the field's focus would bring the keyboard back over the pick and its
            // "Open … book" (QC 2026-12-07).
            if (!narrow && !touchScreen()) triggerRef.current?.focus({ preventScroll: true });
          }}
          onDismiss={() => {
            search.dismissQuestion();
            triggerRef.current?.focus({ preventScroll: true });
          }}
        />
      </div>
    ) : null;

  // Round 2 is built for wide screens; a phone keeps round 1 until its layout is drawn.
  const roundTwo = open && !narrow && typeof document !== "undefined";
  return (
    <>
      {fieldNode}
      {roundTwo && (
        <>
          <WheelSearch
            search={search}
            catalog={catalog}
            fieldMark={fieldMark}
            onOpen={(card, element, chapter) => {
              loadBook(card.id);
              loadArt(artFor(card.id, card.design));
              rememberSearchSeed(card.id, search.text.trim());
              setOpened({ card, origin: originOf(element), chapter });
            }}
          />
          {(search.resting || threadsNode) &&
            createPortal(
              <div className="sw-under-field">
                {search.resting && <RestingLine />}
                {threadsNode}
              </div>,
              document.body,
            )}
        </>
      )}
      {!roundTwo && typeof document !== "undefined" && createPortal(layerNode, document.body)}
      {!roundTwo && typeof document !== "undefined" && createPortal(questionNode, document.body)}
      {opened && (
        <BookReader
          bookId={opened.card.id}
          card={opened.card}
          origin={opened.origin}
          chapter={opened.chapter}
          onDismiss={() => setOpened(null)}
          onNavigate={() => {
            setOpened(null);
            close();
          }}
        />
      )}
    </>
  );
}

function RestingLine() {
  return (
    <p className="sh-resting" role="status">
      <Spectacles />
      <span>{RESTING_LINE}</span>
    </p>
  );
}

/** A touch screen without a hover pointer, where focusing a field raises the on-screen keyboard. */
function touchScreen(): boolean {
  return Boolean(window.matchMedia?.("(hover: none) and (pointer: coarse)").matches);
}

type Layout = {
  mode: "hand" | "pick" | "shelf";
  books: StagedBook[];
  /** The hand's bottom edge, from the stage's top. */
  baseline: number;
  /** Where the page goes; `bottom` (from the stage's bottom) when it must grow upward, as on the shelf's ledge. */
  page: { index: number; left: number; top: number; bottom?: number; width: number; height: number } | null;
  /** On the shelf: the ledge's height from the stage's bottom, and the top of the band the books and page fill. */
  shelf: { ledge: number; top: number } | null;
};

/** Where every book and the page go, for this state and screen (system.md, "The hand", "The pick", "Hover"). */
export function arrange({
  narrow,
  size,
  keyboard,
  width,
  hand,
  line,
  picks,
  active,
  hovering,
  question,
}: {
  narrow: boolean;
  size: Size;
  keyboard: number;
  width: number;
  hand: BookCard[];
  line: BookCard[];
  picks: number;
  active: number;
  hovering: boolean;
  question: boolean;
}): Layout {
  const height = width * BOOK_RATIO;
  const { width: stageW, height: stageH } = size;
  const travel = (ms: number) => `transform ${ms}ms ${TRAVEL}, --tone ${ms}ms ease`;
  const landing = (ms: number) => `transform ${ms}ms ${spring(ms)}, --tone ${ms}ms ease`;
  // A phone holds the hand in the middle of the screen, raised above the keyboard so the front book stays whole.
  const frontShown = 0.92 * height;
  const baseline = narrow
    ? Math.max(frontShown + 24, Math.min(stageH * 0.72, stageH - keyboard - 8))
    : stageH;
  const fromBottom = stageH - baseline;

  // On the shelf (desktop, the pointer over the books): one row on a ledge, the open book's page beside it.
  if (hovering && line.length) {
    const scale = 0.62;
    const gap = 18;
    const bookW = width * scale;
    const room = PAGE_W * 0.86 + gap;
    const ledge = Math.max(96, stageH * 0.24);
    const at = Math.max(0, Math.min(line.length - 1, active));
    // The row slides so the open book and its page stay on screen.
    let start = -stageW / 2 + 64;
    const pageRight = start + (at + 1) * (bookW + gap) + room;
    if (pageRight > stageW / 2 - 48) start -= pageRight - (stageW / 2 - 48);
    const mid = (line.length - 1) / 2;
    const books = line.map((card, index) => ({
      card,
      place: shelfPlace(index, { width, scale, gap, start, ledge: ledge + 14, room, after: at }),
      motion: landing(SHELF_MS),
      delay: Math.abs(index - mid) * 30,
    }));
    const bookLeft = stageW / 2 + start + at * (bookW + gap);
    return {
      mode: "shelf",
      books,
      baseline,
      shelf: { ledge, top: stageH - ledge - 14 - height * scale - SHELF_MARGIN },
      page: {
        index: at,
        left: bookLeft + bookW - 16,
        top: stageH - ledge - 14 - height * scale + 20,
        // Its foot stays above the ledge however long the page runs.
        bottom: ledge + 14 + 20,
        width: PAGE_W * 0.86,
        height: height * scale - 40,
      },
    };
  }

  // A pick: it lifts out of the hand and turns square to you, its page sliding out beside it.
  if (picks > 0) {
    const at = Math.max(0, Math.min(line.length - 1, active));
    if (narrow) {
      const frontScale = PHONE_FRONT_W / width;
      const top = 16;
      const lift = stageH - top - height * frontScale;
      const books = line.map((card, index) => {
        const offset = index - at;
        const side = Math.sign(offset);
        const place: Place =
          offset === 0
            ? standing(0, lift, frontScale, 40)
            : {
                // Lower than the pick, so they stand behind its page.
                ...standing(
                  side * (PHONE_FRONT_W * 0.82 + (Math.abs(offset) - 1) * 70),
                  lift - height * frontScale * 0.3,
                  frontScale * 0.9,
                ),
                tone: 0.3,
                z: 30 - Math.abs(offset),
              };
        return { card, place, motion: offset === 0 ? landing(PICK_MS) : travel(420) };
      });
      // The pick stays whole; its page slides out under it.
      const pageTop = top + height * frontScale + 14;
      return {
        mode: "pick",
        books,
        baseline,
        shelf: null,
        page: { index: at, left: 16, top: pageTop, width: stageW - 32, height: 0 },
      };
    }
    const group = width + PAGE_W - 16;
    const coverX = -group / 2 + width / 2;
    const top = Math.max(32, Math.min(120, (stageH - height) * 0.3));
    const lift = stageH - top - height;
    const glide = { x: -stageW * 0.18, y: height * 0.32, tone: 0.08 };
    const front = line[at];
    const rest = hand.filter((card) => card.id !== front?.id);
    const books: StagedBook[] = rest.map((card, rank) => {
      // The other picks wait in the hand, closed, raised 70px.
      const raised = line.indexOf(card) < picks ? 70 : 0;
      // A pick going back to wait travels the same arc as the one coming forward, on the same spring, at once.
      return {
        card,
        place: shifted(handPlace(rank, width), { ...glide, y: glide.y - raised }),
        motion: raised ? landing(PICK_MS) : travel(PICK_MS),
      };
    });
    if (front) books.push({ card: front, place: standing(coverX, lift, 1, 40), motion: landing(PICK_MS) });
    return {
      mode: "pick",
      books,
      baseline,
      shelf: null,
      page: {
        index: at,
        left: stageW / 2 - group / 2 + width - 16,
        top: top + 24,
        width: PAGE_W,
        height: height - 48,
      },
    };
  }

  // The hand: fanned up from the bottom edge, the best fit in the middle.
  const tone = question ? 0.16 : 0;
  const books = hand.map((card, rank) => ({
    card,
    place: shifted(handPlace(rank, width), { x: 0, y: -fromBottom, tone }),
    motion: travel(260),
    delay: Math.ceil(rank / 2) * 30,
  }));
  return { mode: "hand", books, baseline, shelf: null, page: null };
}
