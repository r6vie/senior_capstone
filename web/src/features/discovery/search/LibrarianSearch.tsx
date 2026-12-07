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
import { useLibrarianSearch } from "./useLibrarianSearch";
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

type Size = { width: number; height: number };
type Opened = { card: BookCard; origin: BookOrigin };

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
  const search = useLibrarianSearch();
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
    question: search.phase === "question",
  });

  function openBook(card: BookCard, element: HTMLElement) {
    loadBook(card.id);
    loadArt(artFor(card.id, card.design));
    // A checkout started from here hands the Librarian the member's own search words for "Help me write it".
    rememberSearchSeed(card.id, search.text.trim());
    setOpened({ card, origin: originOf(element) });
  }

  const pickFor = (card: BookCard | undefined): Pick | null =>
    (card && picks.find((pick) => pick.book_id === card.id)) || null;
  const pageCard = layout.page ? line[layout.page.index] : undefined;

  // Threads show once a word is complete (a space, or the pause that asks the Librarian), never mid-word, and
  // step aside for a pick, the question or "nothing fits".
  const wordDone = /\s$/.test(search.text) || search.phase !== "typing";
  const chosen = new Set(search.tokens.flatMap((token) => (token.kind === "thread" ? [token.id] : [])));
  const threads =
    open && wordDone && (search.phase === "typing" || search.phase === "reading") && !picks.length
      ? search.threads.filter((thread) => !chosen.has(thread.id))
      : [];

  const showPrompt = open && !search.text && !search.tokens.length;
  const fieldNode = (
    <label className="search" ref={field} data-open={open || undefined}>
      <Magnifier />
      <span className="search-line">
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
          const words = token.kind === "thread" ? token.label : narrow ? token.short : token.label;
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
      {open && search.phase === "reading" && search.looking && (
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
        leaveTimer.current = setTimeout(() => setHovering(false), 240);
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
        {layout.page && pageCard && (
          <div
            className="sh-page-place"
            key={`${pageCard.id}-${layout.mode}`}
            style={
              {
                left: `${layout.page.left}px`,
                top: `${layout.page.top}px`,
                width: `${layout.page.width}px`,
                minHeight: `${layout.page.height}px`,
              } as CSSProperties
            }
          >
            <PickPage
              card={pageCard}
              pick={pickFor(pageCard)}
              picks={pickedBooks.length}
              at={Math.min(active, Math.max(0, pickedBooks.length - 1))}
              onShow={setActive}
              onOpen={(element) => openBook(pageCard, element)}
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
      {threads.length > 0 && (
        <div className="sh-threads">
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
      )}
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
            triggerRef.current?.focus({ preventScroll: true });
          }}
          onDismiss={() => {
            search.dismissQuestion();
            triggerRef.current?.focus({ preventScroll: true });
          }}
        />
      </div>
    ) : null;

  return (
    <>
      {fieldNode}
      {typeof document === "undefined" ? null : createPortal(layerNode, document.body)}
      {typeof document === "undefined" ? null : createPortal(questionNode, document.body)}
      {opened && (
        <BookReader
          bookId={opened.card.id}
          card={opened.card}
          origin={opened.origin}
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

type Layout = {
  mode: "hand" | "pick" | "shelf";
  books: StagedBook[];
  /** The hand's bottom edge, from the stage's top. */
  baseline: number;
  page: { index: number; left: number; top: number; width: number; height: number } | null;
  shelf: { ledge: number } | null;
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
      shelf: { ledge },
      page: {
        index: at,
        left: bookLeft + bookW - 16,
        top: stageH - ledge - 14 - height * scale + 20,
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
        return { card, place, motion: offset === 0 ? landing(520) : travel(420) };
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
      return {
        card,
        place: shifted(handPlace(rank, width), { ...glide, y: glide.y - raised }),
        motion: travel(520),
        delay: raised ? 160 : 0,
      };
    });
    if (front) books.push({ card: front, place: standing(coverX, lift, 1, 40), motion: landing(520) });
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
