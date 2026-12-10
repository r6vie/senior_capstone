import { useEffect, useState } from "react";

// The label under a cover's author name (CoverNames, "The label, hugging the name"; approved by Josef 2026-12-10).
// On a few watercolours the name lands on busy paint and blends in; there, and only there, it sits on a flat label in
// the art's own ground (`--art-ground`, the manifest's nameGround). Josef: "make sure we implement good logic on when
// to show it and when not, so it doesn't appear unnecessarily." So a label is earned by measuring, never by a list:
// under the name's text, in the art itself, more than 2% of the pixels below 3:1 against the cover's ink.
//
// A book is measured once, in the 176 x 257 shelf book (type and art scale together by --bs), and that answer is
// used at every size, so a name never gains a label in one place and loses it in another. ArtImage decides before it
// shows the cover, so the label never arrives after the art. Anything that fails to measure gets no label.

/** A name's answer: whether it has a label, and the label's width in the shelf book's pixels (its widest line). */
type Answer = { on: boolean; width: number };

const answers = new Map<string, Answer>();
const OFF: Answer = { on: false, width: 0 };

// The book's own share of pixels under 3:1 before the name earns a label (on the 12-cover test the three blended
// names measured well over it and the next highest 0.4%).
const BLENDED_SHARE = 0.02;
const LOW_CONTRAST = 3;
// The name's padding across, each side, in the shelf book (ui/styles.css, .book-author).
const PAD_X = 3;
// Pixels measured per shelf-book pixel: the art is sampled at 2x, as a shelf cover is drawn on most screens.
const DENSITY = 2;

function channel(value: number): number {
  const v = value / 255;
  return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
}

function luminance(red: number, green: number, blue: number): number {
  return 0.2126 * channel(red) + 0.7152 * channel(green) + 0.0722 * channel(blue);
}

function hexLuminance(hex: string): number | null {
  const found = /^#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(hex.trim());
  if (!found) return null;
  return luminance(
    ...(found.slice(1, 4).map((part) => Number.parseInt(part, 16)) as [number, number, number]),
  );
}

/** The share of pixels in the image data below 3:1 against a colour of the given luminance. */
export function blendedShare(pixels: Uint8ClampedArray, inkLuminance: number): number {
  let low = 0;
  let count = 0;
  for (let index = 0; index < pixels.length; index += 4) {
    const own = luminance(pixels[index] ?? 0, pixels[index + 1] ?? 0, pixels[index + 2] ?? 0);
    const ratio = (Math.max(own, inkLuminance) + 0.05) / (Math.min(own, inkLuminance) + 0.05);
    if (ratio < LOW_CONTRAST) low++;
    count++;
  }
  return count ? low / count : 0;
}

// The shelf book everything is measured in: off screen, unseen, the plain 176 x 257 book whatever size the cover is.
let frame: HTMLElement | null = null;
function shelfFrame(): HTMLElement {
  if (frame?.isConnected) return frame;
  frame = document.createElement("div");
  frame.className = "book";
  frame.setAttribute("aria-hidden", "true");
  frame.style.cssText = "position:fixed;left:-10000px;top:0;visibility:hidden;pointer-events:none;--bs:1";
  document.body.append(frame);
  return frame;
}

/** Measures one book: its cover's words laid out in the shelf book, the art under the name's lines. */
function measure(cover: HTMLElement, image: HTMLImageElement, ink: number): Answer {
  const host = shelfFrame();
  const copy = cover.cloneNode(true) as HTMLElement;
  for (const art of copy.querySelectorAll(".book-art")) art.remove();
  copy.removeAttribute("data-name-label");
  const name = copy.querySelector<HTMLElement>(":scope > .book-author");
  if (!name) return OFF;
  name.style.width = "";
  host.replaceChildren(copy);
  try {
    const box = copy.getBoundingClientRect();
    const range = document.createRange();
    range.selectNodeContents(name);
    const lines = [...range.getClientRects()].filter((line) => line.width > 0 && line.height > 0);
    if (!lines.length || !box.width || !image.naturalWidth) return OFF;
    const left = Math.min(...lines.map((line) => line.left)) - box.left;
    const top = Math.min(...lines.map((line) => line.top)) - box.top;
    const right = Math.max(...lines.map((line) => line.right)) - box.left;
    const bottom = Math.max(...lines.map((line) => line.bottom)) - box.top;
    const widest = Math.max(...lines.map((line) => line.width));

    // The art fills the cover's outer box, cropped as `object-fit: cover` crops it.
    const fill = Math.max(box.width / image.naturalWidth, box.height / image.naturalHeight);
    const offsetX = (box.width - image.naturalWidth * fill) / 2;
    const offsetY = (box.height - image.naturalHeight * fill) / 2;
    const width = Math.max(1, Math.round((right - left) * DENSITY));
    const height = Math.max(1, Math.round((bottom - top) * DENSITY));
    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;
    const context = canvas.getContext("2d", { willReadFrequently: true });
    if (!context) return OFF;
    context.drawImage(
      image,
      (left - offsetX) / fill,
      (top - offsetY) / fill,
      (right - left) / fill,
      (bottom - top) / fill,
      0,
      0,
      width,
      height,
    );
    const share = blendedShare(context.getImageData(0, 0, width, height).data, ink);
    return { on: share > BLENDED_SHARE, width: Math.ceil(widest + 2 * PAD_X) };
  } finally {
    host.replaceChildren();
  }
}

function show(cover: HTMLElement, name: HTMLElement, answer: Answer) {
  if (answer.on) {
    cover.dataset.nameLabel = "true";
    // The label hugs the name's widest line, not the column; drawn in the shelf book's pixels, it scales with --bs.
    name.style.width = `calc(${answer.width}px * var(--bs, 1))`;
  } else {
    delete cover.dataset.nameLabel;
    name.style.width = "";
  }
}

/** Puts the label on the cover this art belongs to, or takes it off. Returns a promise when the answer waits for the
 *  cover's fonts, so the art can be shown with it; otherwise it has already been applied. */
export function labelName(image: HTMLImageElement): Promise<void> | undefined {
  const cover = image.parentElement;
  if (!cover?.classList.contains("book-cover")) return;
  const name = cover.querySelector<HTMLElement>(":scope > .book-author");
  const ground = cover.style.getPropertyValue("--art-ground").trim();
  const inkColour = cover.style.getPropertyValue("--art-ink").trim();
  // Small and tiny books aren't lettered; covers without a ground (no art data) keep the name as it is.
  if (!name || !ground || !inkColour || cover.closest(".book-sm, .book-xs")) {
    if (name) show(cover, name, OFF);
    return;
  }
  const title = cover.querySelector(".book-title")?.textContent ?? "";
  const key = `${ground}|${inkColour}|${title}|${name.textContent ?? ""}`;
  const known = answers.get(key);
  if (known) {
    show(cover, name, known);
    return;
  }
  const decide = () => {
    let answer = OFF;
    try {
      const ink = hexLuminance(inkColour);
      if (ink !== null && image.complete && image.naturalWidth) answer = measure(cover, image, ink);
    } catch {
      answer = OFF;
    }
    answers.set(key, answer);
    if (cover.isConnected) show(cover, name, answer);
  };
  // Without fonts (or a browser that can't say) there is nothing to lay the name out in: no label.
  const fonts = typeof document === "undefined" ? undefined : document.fonts;
  if (!fonts) {
    show(cover, name, OFF);
    return;
  }
  if (fonts.status === "loaded") {
    decide();
    return;
  }
  return fonts.ready.then(decide, () => show(cover, name, OFF));
}

/** The answer for a book, measured afresh when no cover of it has been drawn yet (a reader opened from a link): the
 *  shelf book's lettering built here, over the art's own picture. */
function answerFor(ground: string, ink: string, cover: string, title: string, name: string): Promise<Answer> {
  const key = `${ground}|${ink}|${title}|${name}`;
  const known = answers.get(key);
  if (known) return Promise.resolve(known);
  if (typeof document === "undefined" || !document.fonts || typeof Image === "undefined")
    return Promise.resolve(OFF);
  const image = new Image();
  image.src = cover;
  return Promise.all([image.decode(), document.fonts.ready])
    .then(() => {
      const again = answers.get(key);
      if (again) return again;
      const book = document.createElement("span");
      book.className = "book-cover";
      book.style.setProperty("--art-ink", ink);
      book.style.setProperty("--art-ground", ground);
      const words = document.createElement("span");
      words.className = "book-title";
      words.textContent = title;
      const author = document.createElement("span");
      author.className = "book-author";
      author.textContent = name;
      book.append(words, author);
      const inkLevel = hexLuminance(ink);
      const answer = inkLevel === null ? OFF : measure(book, image, inkLevel);
      answers.set(key, answer);
      return answer;
    })
    .catch(() => OFF);
}

/** A book's label, for covers lettered outside a shelf cover's own picture (the readers): its width in the shelf
 *  book's pixels if the name has one, else null. The answer the shelf book got, or one measured the same way. */
export function useNameLabel(
  art: { ink: string; nameGround: string; cover: string },
  title: string,
  name: string,
) {
  const key = `${art.nameGround}|${art.ink}|${title}|${name}`;
  const [found, setFound] = useState<{ key: string; answer: Answer } | null>(null);
  useEffect(() => {
    if (answers.has(key) || (!title && !name)) return;
    let live = true;
    void answerFor(art.nameGround, art.ink, art.cover, title, name).then((answer) => {
      if (live) setFound({ key, answer });
    });
    return () => {
      live = false;
    };
  }, [key, art.nameGround, art.ink, art.cover, title, name]);
  const known = answers.get(key) ?? (found?.key === key ? found.answer : OFF);
  return known.on ? known.width : null;
}
