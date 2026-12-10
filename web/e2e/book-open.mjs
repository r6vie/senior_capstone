// Does a book open without a flash? Frame by frame, from the press until the flying book has moved 20px, in Chrome
// and WebKit at 1440 and 390, it checks that (a) the shelf's cover or the reader's is painted at the book's place in
// every frame, (b) in the frame the shelf's cover goes, the reader's cover is exactly where it was (within 1px), and
// from a 3D book its art too, cropped round the spine as the 3D front shows it (within 1px), and (c) in Chrome, whose painted frames can be recorded, no frame shows the paper where the book is.
//
//   npm --prefix web run test:book-open
//
// It builds the app and serves the build (vite preview, the production code), talking to the API on TROVE_API_PORT
// (default 8000), so run the API first (python3 scripts/dev.py). TROVE_SESSION, a sign-in token, signs the browser
// in; without one it runs signed out, and the search case is skipped (search is for members). Chrome and WebKit are Playwright's own
// (npx playwright-core install chromium webkit). CPU is slowed 4× in Chrome as a stand-in for Low Power Mode (WebKit has no
// such switch). CASE=recommended runs the cases whose name has it; chromium or webkit as an argument, one engine.
// Exits 1 when any check fails.

import { mkdtempSync, rmSync } from "node:fs";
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
const PORT = Number(process.env.TROVE_PREVIEW_PORT ?? 4317);
const only = process.argv.slice(2);

// ---------- The app, built and served ----------
const outDir = mkdtempSync(path.join(tmpdir(), "trove-book-open-"));
await build({ root, logLevel: "warn", build: { outDir, emptyOutDir: true } });
const server = await preview({
  root,
  logLevel: "warn",
  build: { outDir },
  preview: { port: PORT, strictPort: true },
});
const origin = `http://localhost:${PORT}`;

// ---------- Sampling, in the page: one record per frame, taken in the frame's animation callbacks ----------
function installSampler() {
  const rect = (element) => {
    if (!element) return null;
    const box = element.getBoundingClientRect();
    return box.width ? [box.x, box.y, box.width, box.height] : null;
  };
  const shown = (element) => {
    if (!element?.isConnected) return false;
    if (getComputedStyle(element).visibility !== "visible") return false;
    for (let at = element; at; at = at.parentElement) {
      const style = getComputedStyle(at);
      if (style.display === "none" || Number(style.opacity) === 0) return false;
    }
    return true;
  };
  window.__sample = (target) => {
    const frames = [];
    const source = document.querySelector("[data-test-source]");
    const cover = source?.querySelector(".book-lift > .book-cover") ?? source?.querySelector(".book-cover");
    let stop = false;
    const readerCover = () => {
      const dialog = document.querySelector("dialog[open]");
      return dialog?.querySelector(".br-cover-front") ?? dialog?.querySelector(".pr-leaf");
    };
    // The moment the shelf's cover goes, caught as it happens (within the app's own frame callback, before that
    // frame is drawn): animation-frame samples can't say whether they ran before or after the app's callback in a
    // frame, and WebKit runs them in either order.
    let held = null;
    const watch = new MutationObserver(() => {
      if (window.__swapAt || !source || source.dataset.under !== undefined || !held) return;
      const reader = readerCover();
      window.__swapAt = { reader: reader && shown(reader) ? rect(reader) : null, held };
    });
    if (source) watch.observe(source, { attributes: true, attributeFilter: ["data-under"] });
    const tick = (now) => {
      if (stop) return;
      const reader = readerCover();
      const art = reader?.querySelector("img");
      if (cover && shown(cover) && source?.dataset.under !== undefined) held = rect(cover);
      frames.push({
        t: now,
        shelf: cover && shown(cover) ? rect(cover) : null,
        shelfRect: rect(cover),
        reader: reader && shown(reader) ? rect(reader) : null,
        readerArt: art ? art.complete && art.naturalWidth > 0 : true,
        // A 3D book's art is cropped round its spine: the flight's must start just where it was (cropLikeCover).
        shelfPainting: source?.closest(".b3-front") ? rect(source.querySelector(".book-art")) : null,
        readerPainting: reader ? rect(reader.querySelector(".br-cover-art, .pr-leaf-art")) : null,
      });
      requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
    window.__stopSampling = () => {
      stop = true;
      watch.disconnect();
      if (window.__swapAt) frames.swapAt = window.__swapAt;
      return frames;
    };
    return target;
  };
}

// ---------- The cases ----------
const near = (a, b, within = 1) => a && b && a.every((value, index) => Math.abs(value - b[index]) <= within);
const moved = (a, b) => Math.max(Math.abs(a[0] - b[0]), Math.abs(a[1] - b[1]));
const show = (box) => (box ? `[${box.map((value) => Math.round(value)).join(", ")}]` : "none");

/** Where to press, and how. Each returns the source book (the element whose cover is the book's place). */
const CASES = [
  { name: "shelf book, hovered", desktop: true, find: ".shelf-row .shelf-books > .book", press: "hover" },
  {
    name: "shelf book, pressed at once",
    desktop: true,
    find: ".shelf-row .shelf-books > .book",
    press: "quick",
  },
  { name: "shelf book, not hovered", find: ".shelf-row .shelf-books > .book", press: "plain" },
  { name: "shelf book, keyboard", desktop: true, find: ".shelf-row .shelf-books > .book", press: "key" },
  // On a wide screen the recommended book is the search pick's 3D book (HeroBook), turned flat before it flies; on a
  // phone the flat lettered book (Josef, 2026-12-09).
  { name: "recommended book", find: ".feature-book .book", press: "hover", hero: true },
  // In search a book opens from the Librarian's pick, brought forward, with Open.
  {
    name: "search, the Librarian's pick",
    search: "hero",
    find: ".sw-layer .sh-hero-book",
    open: "Open",
    press: "click",
  },
];

/** Searches "founder" (the scripted Librarian's example): a fan of books, the front one square in the middle. For
 *  the hero, it answers the Librarian's question too, and the book it recommends comes forward. */
async function openSearch(page, kind) {
  await page.locator("input.search-input, button.search").first().click();
  await page.waitForTimeout(500);
  await page.keyboard.type("founder", { delay: 20 });
  await page.keyboard.press("Enter");
  // What "founder" finds depends on the database's books and the Librarian (scripted or real): with nothing found
  // there is no book to open, which is a skip, not a failure.
  const found = await page
    .waitForSelector(".sh-book:not([data-hidden]) .book-cover img", { timeout: 30_000 })
    .then(
      () => true,
      () => false,
    );
  if (!found) return 'searching "founder" found no books in this database';
  await page.waitForTimeout(3500);
  if (kind === "hero") {
    // The first of the Librarian's offered answers, whatever it asked (scripted or real AI).
    // A list's first answer, or a scale's middle label.
    const choice = page
      .locator(".sh-choice:not(.sh-choice-own):not(.sh-choice-else), .sh-scale-labels button:not([data-end])")
      .first();
    const asked = await choice.waitFor({ timeout: 30_000 }).then(
      () => true,
      () => false,
    );
    if (!asked) return "the Librarian asked no question to answer";
    await choice.click();
    await page
      .waitForSelector(".sw-layer .sh-hero-book .book-cover img", { timeout: 30_000 })
      .catch(() => undefined);
    await page.waitForTimeout(3500);
    return;
  }
  const front = await page.evaluateHandle(() => {
    const middle = window.innerWidth / 2;
    const books = [...document.querySelectorAll(".sh-book:not([data-hidden]) .sh-book-open")];
    const distance = (book) => {
      const box = book.getBoundingClientRect();
      return Math.abs(box.x + box.width / 2 - middle);
    };
    return books.sort((a, b) => distance(a) - distance(b))[0];
  });
  await front.asElement()?.click();
  await page
    .waitForSelector(".sw-layer .sh-hero-book .book-cover img", { timeout: 30_000 })
    .catch(() => undefined);
  await page.waitForTimeout(3500);
}

async function runCase(browser, engine, width, test) {
  const mobile = width < 720;
  const context = await browser.newContext({
    viewport: { width, height: mobile ? 844 : 900 },
    deviceScaleFactor: 2,
    isMobile: mobile,
    hasTouch: mobile,
  });
  if (process.env.TROVE_SESSION)
    await context.addCookies([
      { name: "trove_session", value: process.env.TROVE_SESSION, domain: "localhost", path: "/" },
    ]);
  const page = await context.newPage();
  await page.addInitScript(installSampler);
  try {
    await page.goto(`${origin}/`);
    await page.waitForSelector(".shelf-row .book-cover img", { timeout: 60_000 });
    await page.waitForTimeout(1500);
    // Search is for members: without a session there is no search to open (Josef, 2026-12-06).
    if (test.search && !process.env.TROVE_SESSION)
      return { skipped: "search needs a signed-in member: set TROVE_SESSION to a member's sign-in token" };
    if (test.search) {
      const why = await openSearch(page, test.search);
      if (why) return { skipped: why };
    }
    const place = page.locator(test.find).first();
    if (!(await place.count())) return { skipped: "nothing to press" };
    if (test.hero) {
      const solid = await page.locator(".feature-book .sh-hero-book").count();
      if (solid !== (mobile ? 0 : 1))
        return { failures: [`the recommended book is ${solid ? "the 3D book" : "flat"} at ${width}px`] };
    }
    const button = test.open ? page.getByRole("button", { name: test.open, exact: true }).first() : place;
    await button.scrollIntoViewIfNeeded();
    await page.waitForTimeout(600);
    // The book whose cover is the place: the pressed element's own book, or the hero's front.
    await place.evaluate((element) => {
      const book = element.matches(".book") ? element : element.querySelector(".b3-front .book, .book");
      book?.setAttribute("data-test-source", "");
    });
    let cdp = null;
    const painted = [];
    if (engine === "chromium") {
      cdp = await context.newCDPSession(page);
      await cdp.send("Emulation.setCPUThrottlingRate", { rate: 4 });
      cdp.on("Page.screencastFrame", (frame) => {
        painted.push({
          at: frame.metadata.timestamp,
          data: frame.data,
          cssWidth: frame.metadata.deviceWidth,
        });
        cdp.send("Page.screencastFrameAck", { sessionId: frame.sessionId }).catch(() => undefined);
      });
    }
    const box = await button.boundingBox();
    const centre = { x: box.x + box.width / 2, y: box.y + box.height / 2 };
    if (test.press === "hover" && !mobile) {
      await page.mouse.move(centre.x, centre.y, { steps: 4 });
      await page.waitForTimeout(700);
    } else if (test.press === "key") {
      await page.keyboard.press("Shift");
      await button.focus();
      await page.waitForTimeout(700);
    } else if (!mobile) {
      await page.mouse.move(2, 2);
    }
    if (cdp) await cdp.send("Page.startScreencast", { format: "png", everyNthFrame: 1 });
    await page.waitForTimeout(150);
    const start = await page.evaluate(() => {
      window.__sample();
      return performance.timeOrigin + performance.now();
    });
    if (test.press === "key") await page.keyboard.press("Enter");
    else if (mobile) await button.tap();
    else if (test.press === "plain") await button.evaluate((element) => element.click());
    else await page.mouse.click(centre.x, centre.y);
    await page.waitForTimeout(2500);
    const { frames, swapAt, timeOrigin } = await page.evaluate(() => ({
      frames: window.__stopSampling(),
      swapAt: window.__swapAt ?? null,
      timeOrigin: performance.timeOrigin,
    }));
    if (cdp) {
      await cdp.send("Page.stopScreencast");
      await cdp.send("Emulation.setCPUThrottlingRate", { rate: 1 });
    }
    const checked = judge(frames, swapAt);
    const until = timeOrigin + (frames[Math.min(checked.frames, frames.length - 1)]?.t ?? 0);
    return { ...checked, paperFrames: await blankFrames(browser, painted, start, { frames, until }) };
  } finally {
    await context.close();
  }
}

/** The checks on the DOM's frames: from the press until the reader's cover has moved 20px. */
function judge(frames, swapAt) {
  const failures = [];
  const first = frames.find((frame) => frame.reader)?.reader;
  const place = frames[0]?.shelfRect;
  let swap = null;
  let end = frames.length;
  for (const [index, frame] of frames.entries()) {
    if (first && frame.reader && moved(frame.reader, first) > 20) {
      end = index;
      break;
    }
    const readerThere = frame.reader && frame.readerArt;
    if (!frame.shelf && !readerThere)
      failures.push(
        `frame ${index}: neither cover is painted (reader ${frame.reader ? "art not in" : "not shown"})`,
      );
    if (swap === null && index > 0 && frames[index - 1].shelf && !frame.shelf) {
      swap = index;
      // At the moment the cover went when it was caught (shelf books), else in the first frame without it.
      const [reader, cover] = swapAt ? [swapAt.reader, swapAt.held] : [frame.reader, frame.shelfRect];
      if (!near(reader, cover))
        failures.push(
          `frame ${index}, the swap: reader ${show(reader)} vs shelf ${show(cover)} (place ${show(place)})`,
        );
    }
  }
  if (!first) failures.push("the reader's cover never showed");
  // Where the book pressed stays (search), there is no swap: the reader's first frame must sit on it all the same.
  const shown = frames.findIndex((frame) => frame.reader);
  if (swap === null && shown >= 0 && !near(frames[shown].reader, frames[shown].shelfRect))
    failures.push(
      `frame ${shown}, the reader's first: reader ${show(frames[shown].reader)} vs book ${show(frames[shown].shelfRect)}`,
    );
  // From a 3D book: in the reader's first frame its art is cropped and placed as the 3D front's, within 1px.
  const art = shown >= 0 ? frames[shown] : null;
  if (art?.shelfPainting && !near(art.readerPainting, art.shelfPainting))
    failures.push(
      `frame ${shown}, the art: reader ${show(art.readerPainting)} vs the 3D front's ${show(art.shelfPainting)}`,
    );
  return { frames: end, swap, failures };
}

/** Chrome's painted frames between the press and the end of the check: any whose book place is mostly paper. */
async function blankFrames(browser, painted, start, checked) {
  const place = checked.frames[0]?.shelfRect;
  if (!painted.length || !place) return null;
  const until = checked.until;
  const page = await browser.newPage();
  const blank = [];
  let checkedFrames = 0;
  try {
    for (const frame of painted) {
      const at = frame.at * 1000;
      if (at < start || at > until) continue;
      const paper = await page.evaluate(
        async ({ data, place, cssWidth }) => {
          const image = await createImageBitmap(await (await fetch(`data:image/png;base64,${data}`)).blob());
          const k = image.width / cssWidth;
          const canvas = new OffscreenCanvas(image.width, image.height);
          const context = canvas.getContext("2d");
          context.drawImage(image, 0, 0);
          // The middle of the place, clear of its edges, where the cover's art and lettering are.
          const [x, y, w, h] = place;
          const pixels = context.getImageData(
            Math.round((x + w * 0.15) * k),
            Math.round((y + h * 0.15) * k),
            Math.max(1, Math.round(w * 0.7 * k)),
            Math.max(1, Math.round(h * 0.7 * k)),
          ).data;
          let light = 0;
          for (let index = 0; index < pixels.length; index += 4)
            if (pixels[index] > 240 && pixels[index + 1] > 240 && pixels[index + 2] > 235) light += 1;
          return light / (pixels.length / 4);
        },
        { data: frame.data, place, cssWidth: frame.cssWidth },
      );
      checkedFrames += 1;
      if (paper > 0.9) blank.push(Math.round(at - start));
    }
  } finally {
    await page.close();
  }
  return { blank, checkedFrames };
}

// ---------- Run ----------
let failed = 0;
const engines = [
  ["chromium", () => chromium.launch({ executablePath: CHROME, headless: true })],
  ["webkit", () => webkit.launch({ headless: true })],
];
try {
  for (const [engine, launch] of engines) {
    if (only.length && !only.includes(engine)) continue;
    const browser = await launch();
    for (const width of [1440, 390]) {
      for (const test of CASES) {
        if (test.desktop && width < 720) continue;
        if (process.env.CASE && !test.name.includes(process.env.CASE)) continue;
        const result = await runCase(browser, engine, width, test).catch((error) => ({
          error: String(error),
        }));
        const bad = result.error || result.failures?.length || result.paperFrames?.blank.length;
        if (bad) failed += 1;
        const verdict = result.skipped ? `skipped (${result.skipped})` : bad ? "FAIL" : "ok";
        const swap = result.swap != null ? `, swap at frame ${result.swap}` : "";
        const painted = result.paperFrames
          ? `, ${result.paperFrames.checkedFrames} painted frames looked at`
          : "";
        console.log(
          `${engine} ${width} · ${test.name}: ${verdict}${swap || painted ? ` (${(swap + painted).slice(2)})` : ""}`,
        );
        for (const line of result.failures ?? []) console.log(`    ${line}`);
        if (result.paperFrames?.blank.length)
          console.log(
            `    paper at the book's place at ${result.paperFrames.blank.join(", ")}ms after the press`,
          );
        if (result.error) console.log(`    ${result.error.split("\n")[0]}`);
      }
    }
    await browser.close();
  }
} finally {
  server.httpServer.close();
  rmSync(outDir, { recursive: true, force: true });
}
process.exit(failed ? 1 : 0);
