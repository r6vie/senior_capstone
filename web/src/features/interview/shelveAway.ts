import { artFor, loadArt } from "../../ui/art/bookArt";
import type { BookOrigin } from "../discovery/BookReader";
import { loadBook, loadOwnBook } from "../discovery/bookPreload";
import { reducedMotion } from "./librarian/pen";

// Putting the book on the shelf (Josef, 2026-12-10): no screen of its own. The open book closes as a book on the shelf
// closes, the library dissolving in behind it, and then it drops off the foot of the screen, gathering speed like a
// dropped thing (eased in, never out). The member simply ends up in the library.
//
// Where the review opens the book as a spread (wide screens), the close is the library's own: the book screen
// (discovery/BookReader.tsx) takes over from the review's open book, laid over it exactly, and closes as onto a shelf
// book, but one below the foot of the screen (ShelfPage renders it, unseen), so the book closes, moves back and
// falls away in one motion, gathering speed (BookReader.css, data-shelving). On a phone the review's pages are
// stacked, with no cover to close: they move back to the middle and drop.
//
// The library is a different route, so the interview's page is gone the moment it shows. What dissolves is a copy of
// the page as it was at the press, laid over everything but the book screen (which is in the top layer).

/** The library coming through as the page goes: as long as the book screen's close (BookReader.css, data-shelving). */
const DISSOLVE_MS = 950;
/** The book it closes onto, below the screen's foot: this much of the window's height, a shelf book's shape. */
const CLOSED_HEIGHT = 0.3;
const SHELF_BOOK = { width: 176, height: 257 };
/** A phone's stacked pages go back and down off the screen, smaller, in one motion that gathers speed (the spread's
 *  close's own curve and length, BookReader.css). */
const STACK_SCALE = 0.5;
const FALL_SCALE = 0.85;
const AWAY_MS = 1000;
const BACK_EASE = "cubic-bezier(0.4, 0, 0.25, 1)";
const THROW_EASE = "cubic-bezier(0.3, 0, 0.6, 0.5)";
/** Reduced motion: the page simply fades to the library. */
const FADE_MS = 220;
/** Longest the book's contents and pictures may take before the close goes on without them. */
const PRELOAD_MAX_MS = 700;
/** Longest the book screen may take to start closing before the copy goes anyway. */
const CLOSE_START_MAX_MS = 2000;

const wait = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));
const frame = () => new Promise<number>((resolve) => requestAnimationFrame(resolve));

/** The book to put on the shelf. */
export interface ShelvedBook {
  id: string;
  title: string;
  authorName: string;
  design?: string | null;
}

/** Where the book screen takes over (`over`, the review's open book) and the book it closes onto (`closeTo`). */
export interface Shelving {
  over: BookOrigin;
  closeTo: BookOrigin;
  book: ShelvedBook;
}

/** A copy of the app as it is now, laid over it exactly: its ids taken out (they'd clash with the library's), its
 *  canvases drawn and its pictures decoded at once, so the copy shows the same frame. Opaque, the page's own paper to
 *  the foot of the window, so the library under it shows only as it dissolves. */
function copyOfPage(root: HTMLElement, layer: HTMLElement): HTMLElement {
  const copy = root.cloneNode(true) as HTMLElement;
  copy.removeAttribute("id");
  for (const element of copy.querySelectorAll("[id]")) element.removeAttribute("id");
  const from = root.querySelectorAll("canvas");
  copy.querySelectorAll("canvas").forEach((canvas, index) => {
    const source = from[index];
    if (source?.width) canvas.getContext("2d")?.drawImage(source, 0, 0);
  });
  // Each picture as a canvas already drawn: a copied <img> decodes again, and showed white for a frame or two.
  const pictures = root.querySelectorAll("img");
  copy.querySelectorAll("img").forEach((picture, index) => {
    const source = pictures[index];
    if (!source?.complete || !source.naturalWidth) return;
    const canvas = document.createElement("canvas");
    canvas.width = source.naturalWidth;
    canvas.height = source.naturalHeight;
    canvas.getContext("2d")?.drawImage(source, 0, 0);
    canvas.className = picture.className;
    canvas.setAttribute("style", picture.getAttribute("style") ?? "");
    canvas.setAttribute("aria-hidden", "true");
    // As the picture was laid out: its size and fit come from its classes; what the img alone gave them is set here.
    const look = getComputedStyle(source);
    Object.assign(canvas.style, {
      width: look.width,
      height: look.height,
      objectFit: look.objectFit,
      objectPosition: look.objectPosition,
    });
    picture.replaceWith(canvas);
  });
  const paper = getComputedStyle(document.body).backgroundColor;
  Object.assign(copy.style, {
    position: "absolute",
    left: "0",
    top: `${-window.scrollY}px`,
    width: `${root.getBoundingClientRect().width}px`,
    minHeight: `${window.innerHeight + window.scrollY}px`,
    margin: "0",
  });
  // See-through for its first frames, while the page itself is still under it: a copied element's first frame can
  // miss what it draws (the painting, the spine's tabs: one white frame in Josef's video, 2026-12-10), and the page
  // shows through instead. Its paper goes on before the library replaces the page (shelveAway).
  copy.dataset.paper =
    paper === "rgba(0, 0, 0, 0)" ? getComputedStyle(document.documentElement).backgroundColor : paper;
  layer.append(copy);
  // A copied element starts its CSS animations over (the painting's and the spine's arrival), so the copy's first frame
  // showed the page without them (Josef's video, 2026-12-10): each is put at its end, as the page is now.
  for (const motion of copy.getAnimations?.({ subtree: true }) ?? []) {
    try {
      motion.finish();
    } catch {
      // An endless one can't finish; it goes on as it was.
    }
  }
  return copy;
}

/** A layer over the whole window, above the app (the book screen's dialog is above it, in the top layer). */
function overlay(): HTMLElement {
  const layer = document.createElement("div");
  layer.className = "shelve-away";
  layer.setAttribute("aria-hidden", "true");
  Object.assign(layer.style, {
    position: "fixed",
    inset: "0",
    zIndex: "2147483000",
    overflow: "hidden",
    pointerEvents: "none",
  });
  document.body.append(layer);
  return layer;
}

/** Longest the shelf may take to draw before the book closes anyway. Its own books count, not the one it closes
 *  onto (ShelfPage's stand-in), which is there at once. */
const SETTLE_MAX_MS = 1500;
/** The shelf has stopped changing for this long: its books are in. */
const QUIET_MS = 150;

/** Until the page under the copy has drawn what it will show: nothing in it has changed for a moment and its
 *  pictures have loaded, or `max` has passed. */
function drawn(root: HTMLElement, max: number): Promise<void> {
  return new Promise((resolve) => {
    const began = performance.now();
    let changed = performance.now();
    const watch = new MutationObserver(() => {
      changed = performance.now();
    });
    watch.observe(root, { childList: true, subtree: true, attributes: true });
    const look = () => {
      const now = performance.now();
      const pictures = [...root.querySelectorAll("img")].every((picture) => picture.complete);
      if (
        now - began >= max ||
        (now - changed >= QUIET_MS && pictures && root.querySelector(".book:not(.shelve-stand .book)"))
      ) {
        watch.disconnect();
        resolve();
      } else requestAnimationFrame(look);
    };
    requestAnimationFrame(look);
  });
}

/** Until `found` gives something, or `max` has passed. */
async function until<T>(found: () => T | null | undefined, max: number): Promise<T | null> {
  const began = performance.now();
  for (;;) {
    const thing = found();
    if (thing) return thing;
    if (performance.now() - began >= max) return null;
    await frame();
  }
}

/** Close the review's open book and go to the library: `go` with where the book screen takes over, where the review
 *  opens the book as a spread, else `go(null)` straight to the library. Resolves once the review's page is gone. */
export async function shelveAway(book: ShelvedBook, go: (shelving: Shelving | null) => void): Promise<void> {
  const root = document.getElementById("root");
  const open = document.querySelector<HTMLElement>(".rv-open");
  const layer = root ? overlay() : null;
  const page = root && layer ? copyOfPage(root, layer) : null;
  // Reduced motion, or no open book: the page simply fades to the library, rather than cutting.
  if (!root || !layer || !page || !open || reducedMotion() || typeof page.animate !== "function") {
    if (page) page.style.background = page.dataset.paper ?? "";
    go(null);
    if (page && typeof page.animate === "function")
      await page.animate([{ opacity: 1 }, { opacity: 0 }], { duration: FADE_MS, fill: "forwards" }).finished;
    layer?.remove();
    return;
  }
  await frame();
  await frame();
  page.style.background = page.dataset.paper ?? "";
  const box = open.getBoundingClientRect();
  // The review opens the book as a spread from this width (RevealParts.css); below it the pages are stacked.
  const spread = window.matchMedia("(min-width: 1100px)").matches;
  const copied = page.querySelector<HTMLElement>(".rv-open");

  if (spread) {
    // The book screen opens on its contents and pictures, so it takes over with them in (never blank pages).
    await Promise.race([
      Promise.all([
        loadBook(book.id).catch(() => null),
        loadOwnBook().catch(() => null),
        loadArt(artFor(book.id, book.design)).catch(() => null),
      ]),
      wait(PRELOAD_MAX_MS),
    ]);
    const height = window.innerHeight * CLOSED_HEIGHT;
    const width = (height * SHELF_BOOK.width) / SHELF_BOOK.height;
    go({
      over: { x: box.left, y: box.top, width: box.width, height: box.height },
      closeTo: { x: (window.innerWidth - width) / 2, y: window.innerHeight + 24, width, height },
      book,
    });
    // The book screen, over the review's book, closes once it has its pages and the shelf under the copy is drawn,
    // so the shelf, not blank paper, dissolves in as the book closes.
    // Once the book screen is drawn with its pictures, its book is the only one: the review's, in the copy, goes
    // (left under it, it showed round its edge while the shelf loaded; Josef, 2026-12-10).
    const reader = await until(
      () => document.querySelector<HTMLElement>(".book-reader[data-shelving-ready]"),
      CLOSE_START_MAX_MS,
    );
    // Its pictures decoded and painted first: hidden on the frame the reader mounted, the copy uncovered a page
    // whose painting wasn't drawn yet, a white flash (Josef's video, 2026-12-10).
    const pictures = [...(reader?.querySelectorAll("img") ?? [])].map((picture) =>
      picture.decode().catch(() => {}),
    );
    await Promise.race([Promise.all(pictures), new Promise((done) => setTimeout(done, SETTLE_MAX_MS))]);
    // Decoded isn't yet painted: the book's 3D layers take a few frames more, and shown at once its painting and the
    // spine's tabs were missing for one (BookReader.css, data-shelving-shown). Then it shows as the copy goes.
    for (let count = 0; count < 3; count++) await frame();
    if (reader) reader.dataset.shelvingShown = "true";
    copied?.style.setProperty("visibility", "hidden");
    await drawn(root, SETTLE_MAX_MS);
    reader?.dispatchEvent(new Event("shelve"));
    await until(() => document.querySelector(".book-reader[data-leave]"), CLOSE_START_MAX_MS);
    await page.animate([{ opacity: 1 }, { opacity: 0 }], {
      duration: DISSOLVE_MS,
      easing: "ease",
      fill: "forwards",
    }).finished;
    layer.remove();
    return;
  }

  // A phone: the stacked pages move back to the middle, then drop, as the library dissolves in.
  copied?.style.setProperty("visibility", "hidden");
  const alone = copyOfPage(root, layer);
  alone.style.visibility = "hidden";
  alone.style.background = "transparent";
  const falling = alone.querySelector<HTMLElement>(".rv-open");
  if (falling) falling.style.visibility = "visible";
  await frame();
  go(null);
  // As on a wide screen, the library is drawn under the page before it dissolves in: it came in blank paper first,
  // then all at once (Josef's videos, 2026-12-10).
  await drawn(root, SETTLE_MAX_MS);
  const dissolve = page.animate([{ opacity: 1 }, { opacity: 0 }], {
    duration: DISSOLVE_MS,
    easing: "ease",
    fill: "forwards",
  }).finished;
  if (falling) {
    // Back (smaller) first, starting slowly, as if zoomed out, then thrown down off the screen, gathering speed: scale
    // and drop on their own curves, so one runs round into the other (as the spread's close, BookReader.css).
    const centre = { x: box.left + box.width / 2, y: box.top + box.height / 2 };
    const scale = STACK_SCALE * FALL_SCALE;
    const drop = window.innerHeight + 24 + (box.height * scale) / 2 - centre.y;
    const back = falling.animate(
      [{ scale: "1", easing: BACK_EASE }, { scale: String(scale), offset: 0.55 }, { scale: String(scale) }],
      {
        duration: AWAY_MS,
        fill: "forwards",
      },
    );
    const thrown = falling.animate(
      [
        { translate: "0 0" },
        { translate: "0 0", offset: 0.1, easing: THROW_EASE },
        { translate: `${window.innerWidth / 2 - centre.x}px ${drop}px` },
      ],
      { duration: AWAY_MS, fill: "forwards" },
    );
    await Promise.all([back.finished, thrown.finished]);
  }
  await dissolve;
  layer.remove();
}
