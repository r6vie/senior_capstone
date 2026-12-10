// Does search fit the window, and do the spectacles keep to their place as it changes? In a production build (vite
// preview), in Chrome and WebKit, the window is resized live through 1440x900, 1280x720, 1024x640, 900x600, 800x500,
// 390x664 and 844x390 and back (Josef 2026-12-08: after a resize the spectacles stayed where the old centre was, and in
// a short window the wheel rode up over the line). After each resize:
//   - nothing overlaps: the line, Join, the spectacles' ink, the search field, the front book and the Librarian's
//     question; with a book up, the book and its words against the row. Allowed: the spectacles at their mark in the
//     words (that is their place), and a visitor's spectacles resting on the top of the book they read, up to the
//     half of their ink, as the board draws them (SearchVisitorA);
//   - the spectacles are centred over their anchor within 1px: the window's middle (the front book's) when idle, or
//     the mark they sit at (the note's, the question's).
// A visitor's Librarian reads a book every 4s, so a visitor is sampled over a whole round of it at each size.
// Visitor always; a member's idle, book-up and question scenes too with a session (AI_MODE=scripted answers
// "engines" with a book and asks about "start a company"). smart-search.md, "Fitting the window".
//
//   TROVE_API_PORT=8000 TROVE_SESSION=<token> npm --prefix web run test:search-resize
//
// Exits 1 when any check fails.

import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium, webkit } from "playwright-core";
import { build, preview } from "vite";

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, "..");
// Playwright's own headless Chromium unless CHROME_PATH names a browser: the installed Chrome app shows on the
// screen and takes focus on macOS, even headless.
const CHROME = process.env.CHROME_PATH;
const PORT = Number(process.env.TROVE_PREVIEW_PORT ?? 4321);
const SIZES = [
  [1440, 900],
  [1280, 720],
  [1024, 640],
  [900, 600],
  [800, 500],
  [390, 664],
  [844, 390],
];
const ROUTE = [...SIZES, ...SIZES.slice(0, -1).reverse()];
/** A visitor's spectacles may rest this share of their ink on the book they read (the board's at 1440x900: 24px, nearly half). */
const READING = 0.5;
const only = process.argv.slice(2);
const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

const outDir = mkdtempSync(path.join(tmpdir(), "trove-search-resize-"));
await build({ root, logLevel: "warn", build: { outDir, emptyOutDir: true } });
const server = await preview({
  root,
  logLevel: "warn",
  build: { outDir },
  preview: { port: PORT, strictPort: true },
});
const origin = `http://localhost:${PORT}`;

/** Everything on screen that must not overlap, as boxes, and where the spectacles are against their anchor. */
function read() {
  const shown = (element) => {
    if (!element) return null;
    for (let at = element; at; at = at.parentElement) {
      const style = getComputedStyle(at);
      if (style.display === "none" || style.visibility === "hidden" || Number(style.opacity) < 0.05)
        return null;
    }
    const box = element.getBoundingClientRect();
    return box.width && box.height
      ? { left: box.left, top: box.top, right: box.right, bottom: box.bottom }
      : null;
  };
  const specs = document.querySelector(".sh-specs");
  // Their ink, not their box (which keeps room around the glyph for its moves).
  let ink = null;
  if (shown(specs))
    for (const part of specs.querySelectorAll("svg path, svg ellipse, svg circle, svg line, svg rect")) {
      const box = part.getBoundingClientRect();
      if (!box.width && !box.height) continue;
      ink = ink
        ? {
            left: Math.min(ink.left, box.left),
            top: Math.min(ink.top, box.top),
            right: Math.max(ink.right, box.right),
            bottom: Math.max(ink.bottom, box.bottom),
          }
        : { left: box.left, top: box.top, right: box.right, bottom: box.bottom };
    }
  const books = [...document.querySelectorAll(".sh-stage .sh-book:not([data-leaving])")].filter(
    (book) => Number(getComputedStyle(book).opacity) > 0.5,
  );
  const deepest = Math.max(...books.map((book) => Number(getComputedStyle(book).zIndex)));
  const front = books.find((book) => Number(getComputedStyle(book).zIndex) === deepest);
  const inWindow = (box) => box && { ...box, bottom: Math.min(box.bottom, innerHeight) };
  const hero = document.querySelector(".sw-layer .sh-hero-book");
  // The spectacles' glyph: 106 x 40 inside a box drawn 136 x 68 (Specs.tsx), so its middle is 34/68 down.
  const glyph = specs
    ? { x: specs.offsetLeft + specs.offsetWidth / 2, y: specs.offsetTop + specs.offsetWidth * (34 / 136) }
    : null;
  const mark = [...document.querySelectorAll(".sw-words:not([data-leaving]) .sw-mark, .sh-question .sh-mark")]
    .map((element) => element.getBoundingClientRect())
    .find((box) => box.width > 0);
  return {
    width: innerWidth,
    up: Boolean(hero),
    moving: specs?.getAnimations().length ?? 0,
    glyph,
    mark: mark ? { x: mark.left + mark.width / 2, y: mark.top + mark.height / 2 } : null,
    boxes: {
      line: shown(document.querySelector(".sw-say:not([data-out]), .sv-say")),
      join: shown(document.querySelector(".sv-join")),
      specs: ink,
      field: shown(document.querySelector(".top-bar label.search")),
      front: hero ? null : inWindow(shown(front?.querySelector(".book") ?? front)),
      question: shown(document.querySelector(".sh-question")),
      book: shown(hero),
      words: shown(document.querySelector(".sw-words:not([data-leaving])")),
    },
    row: hero ? books.map((book) => inWindow(book.getBoundingClientRect())) : [],
  };
}

const cross = (a, b) => {
  const x = Math.min(a.right, b.right) - Math.max(a.left, b.left);
  const y = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
  return x > 1 && y > 1 ? y : 0;
};

/** What is wrong on screen now. */
function judge(seen, who) {
  const problems = [];
  const names = Object.keys(seen.boxes);
  for (let i = 0; i < names.length; i++)
    for (let j = i + 1; j < names.length; j++) {
      const [a, b] = [names[i], names[j]];
      const one = seen.boxes[a];
      const two = seen.boxes[b];
      if (!one || !two) continue;
      const depth = cross(one, two);
      if (!depth) continue;
      // Their place with a book up, or the question's, is the mark in the words.
      if (a === "specs" && (b === "words" || b === "question") && seen.mark) continue;
      if (
        who === "visitor" &&
        a === "specs" &&
        b === "front" &&
        depth <= READING * (one.bottom - one.top) + 1
      )
        continue;
      problems.push(`${a} over ${b} by ${Math.round(depth)}px`);
    }
  for (const name of ["book", "words"]) {
    const box = seen.boxes[name];
    if (!box) continue;
    const depth = Math.max(0, ...seen.row.map((book) => cross(box, book)));
    if (depth) problems.push(`${name} over the row by ${Math.round(depth)}px`);
  }
  return problems;
}

/** Off their anchor by more than 1px: a mark's middle, or else (idle) the window's middle. */
function offAnchor(seen) {
  if (!seen.glyph) return [];
  if (seen.mark) {
    const off = Math.max(Math.abs(seen.glyph.x - seen.mark.x), Math.abs(seen.glyph.y - seen.mark.y));
    return off > 1 ? [`${off.toFixed(1)}px off their mark`] : [];
  }
  const off = Math.abs(seen.glyph.x - seen.width / 2);
  return off > 1 ? [`${off.toFixed(1)}px off the middle`] : [];
}

/** Settled: their own move over (a resize puts them in place at once; a move they were on finishes). */
async function settled(page) {
  for (let tries = 0; tries < 40; tries++) {
    if (!(await page.evaluate(() => document.querySelector(".sh-specs")?.getAnimations().length ?? 0)))
      return;
    await wait(100);
  }
}

const scenes = {
  visitor: { session: false, keys: null, browse: true },
  "visitor typed": { session: false, keys: "f", centred: true },
  "member idle": { session: true, keys: null, centred: true },
  "member book up": { session: true, keys: "engines", enter: true, centred: true },
  "member question": { session: true, keys: "start a company", enter: true, centred: true },
};

let failed = 0;
const engines = {
  chromium: () => chromium.launch({ executablePath: CHROME, headless: true }),
  webkit: () => webkit.launch({ headless: true }),
};
for (const [engineName, launch] of Object.entries(engines)) {
  if (only.length && !only.includes(engineName)) continue;
  const browser = await launch();
  for (const [name, scene] of Object.entries(scenes)) {
    if (scene.session && !process.env.TROVE_SESSION) continue;
    const [width, height] = ROUTE[0];
    const context = await browser.newContext({ viewport: { width, height } });
    if (scene.session)
      await context.addCookies([
        { name: "trove_session", value: process.env.TROVE_SESSION, domain: "localhost", path: "/" },
      ]);
    const page = await context.newPage();
    await page.goto(origin);
    await wait(1200);
    const field = page.locator("label.search input").first();
    await field.click();
    await wait(3500);
    if (scene.keys) {
      await field.pressSequentially(scene.keys, { delay: 60 });
      if (scene.enter) await page.keyboard.press("Enter");
      await wait(scene.enter ? 7000 : 1500);
    }
    const lines = [];
    for (const [w, h] of ROUTE) {
      await page.setViewportSize({ width: w, height: h });
      await wait(400);
      await settled(page);
      const problems = new Set();
      // A visitor over a round of reading; otherwise once, settled.
      const until = Date.now() + (scene.browse ? 4500 : 0);
      do {
        const seen = await page.evaluate(read);
        for (const problem of judge(seen, scene.session ? "member" : "visitor")) problems.add(problem);
        if (scene.centred && !seen.moving) for (const problem of offAnchor(seen)) problems.add(problem);
        if (scene.browse) await wait(250);
      } while (Date.now() < until);
      lines.push(`  ${w}x${h}: ${problems.size ? [...problems].join("; ") : "ok"}`);
      failed += problems.size;
    }
    console.log(`${engineName} ${name}\n${lines.join("\n")}`);
    await context.close();
  }
  await browser.close();
}
await server.close();
if (!process.env.TROVE_SESSION) console.log("No TROVE_SESSION: the member's scenes were not run.");
console.log(
  failed ? `${failed} problems` : "Search fits every size, and the spectacles keep to their place.",
);
process.exit(failed ? 1 : 0);
