// Does the search wheel move cleanly? Frame by frame, in a production build (vite preview), in Chrome and WebKit at
// 1440 and 390: "founder" is typed and then deleted a letter at a time down to empty (Josef 2026-12-08: the last
// delete spun the wheel behind the front book, through other books). Every frame records each book's box, depth and
// whether it is going. A frame fails when two overlapping books have depths against their positions (the one nearer
// the middle must be over), when a going book is over a nearer one, or when a book moves faster than 12px/ms. Keys
// come under the search's 1s pause, so the Librarian isn't asked. smart-search.md, "How the wheel's books move".
//
//   TROVE_API_PORT=8000 TROVE_SESSION=<token> npm --prefix web run test:search-wheel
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
const PORT = Number(process.env.TROVE_PREVIEW_PORT ?? 4319);
const WORD = "founder";
const GAP_MS = 850;
const FASTEST = 12;
const only = process.argv.slice(2);
const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

const outDir = mkdtempSync(path.join(tmpdir(), "trove-search-wheel-"));
await build({ root, logLevel: "warn", build: { outDir, emptyOutDir: true } });
const server = await preview({
  root,
  logLevel: "warn",
  build: { outDir },
  preview: { port: PORT, strictPort: true },
});
const origin = `http://localhost:${PORT}`;

function installSampler() {
  window.__start = () => {
    const frames = [];
    let stop = false;
    const tick = (now) => {
      if (stop) return;
      const books = [...document.querySelectorAll(".sh-stage .sh-book")].map((element) => {
        const box = element.getBoundingClientRect();
        const style = getComputedStyle(element);
        return {
          id: element.dataset.id,
          going: element.hasAttribute("data-leaving"),
          x: box.left,
          y: box.top,
          w: box.width,
          h: box.height,
          z: Number(style.zIndex),
          shown: Number(style.opacity),
        };
      });
      frames.push({ at: now, books });
      requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
    window.__stop = () => {
      stop = true;
      return frames;
    };
  };
}

/** What is wrong in one key's frames. */
function judge(frames, width) {
  const middle = width / 2;
  const fromMiddle = (book) => Math.abs(book.x + book.w / 2 - middle);
  const problems = [];
  for (let at = 1; at < frames.length; at++) {
    const before = new Map(frames[at - 1].books.map((book) => [`${book.id}${book.going}`, book]));
    const ms = frames[at].at - frames[at - 1].at || 16;
    const books = frames[at].books.filter((book) => book.shown > 0.3);
    for (const book of books) {
      const was = before.get(`${book.id}${book.going}`);
      const speed = was && !book.going ? Math.abs(book.x - was.x) / ms : 0;
      if (speed > FASTEST) problems.push(`${book.id.slice(0, 6)} at ${speed.toFixed(1)}px/ms`);
    }
    for (let i = 0; i < books.length; i++) {
      for (let j = i + 1; j < books.length; j++) {
        const [a, b] = [books[i], books[j]];
        const across = Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x);
        const down = Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y);
        if (across < 6 || down < 6 || (a.going && b.going)) continue;
        if (Math.abs(fromMiddle(a) - fromMiddle(b)) < 12) continue;
        const [near, far] = fromMiddle(a) < fromMiddle(b) ? [a, b] : [b, a];
        if (far.going && !near.going && far.z >= near.z)
          problems.push(`going ${far.id.slice(0, 6)} over nearer ${near.id.slice(0, 6)}`);
        if (!near.going && !far.going && near.z < far.z)
          problems.push(`${near.id.slice(0, 6)} under ${far.id.slice(0, 6)}`);
      }
    }
  }
  return [...new Set(problems)];
}

let failed = false;
const engines = {
  chromium: () => chromium.launch({ executablePath: CHROME, headless: true }),
  webkit: () => webkit.launch({ headless: true }),
};
for (const [engineName, launch] of Object.entries(engines)) {
  if (only.length && !only.some((word) => word === engineName)) continue;
  const browser = await launch();
  for (const width of [1440, 390]) {
    const phone = width < 720;
    const context = await browser.newContext({
      viewport: { width, height: phone ? 844 : 900 },
      deviceScaleFactor: phone ? 2 : 1,
      isMobile: engineName === "chromium" && phone,
      hasTouch: phone,
    });
    if (process.env.TROVE_SESSION)
      await context.addCookies([
        { name: "trove_session", value: process.env.TROVE_SESSION, domain: "localhost", path: "/" },
      ]);
    const page = await context.newPage();
    await page.addInitScript(installSampler);
    await page.goto(origin);
    await page.locator("label.search input").first().click();
    await wait(2500);
    const field = page.locator("label.search input").first();
    const keys = [...WORD].map((letter) => [letter, `+${letter}`]);
    for (let left = WORD.length; left > 0; left--)
      keys.push(["Backspace", `-${WORD.slice(0, left - 1) || "(empty)"}`]);
    const problems = [];
    for (const [index, [key, label]] of keys.entries()) {
      await page.evaluate(() => window.__start());
      await field.press(key);
      await wait(index === keys.length - 1 ? 2000 : GAP_MS);
      const frames = await page.evaluate(() => window.__stop());
      for (const problem of judge(frames, width)) problems.push(`${label}: ${problem}`);
    }
    const line = `${engineName} ${width}: ${problems.length ? `${problems.length} problems` : "clean"}`;
    console.log(problems.length ? `${line}\n  ${problems.slice(0, 12).join("\n  ")}` : line);
    failed ||= problems.length > 0;
    await context.close();
  }
  await browser.close();
}
await server.close();
process.exit(failed ? 1 : 0);
