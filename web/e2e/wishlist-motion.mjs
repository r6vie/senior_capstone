// The Wishlist shelf and the ribbon in motion (Josef, 2026-12-09), in Chrome and WebKit at 1440 and 390:
//   - bookmarking a book adds the Wishlist shelf with a fade, and nothing on the page moves (the scroll position and
//     every shelf above stay put, frame by frame);
//   - taking off the last bookmark keeps the shelf while the book is open (it flies home to its place), then the
//     shelf fades and closes up: no frame moves the page more than a glide's step, nothing above moves on the
//     document, and when it's gone the page is as it was before the shelf came;
//   - a bookmarked cover's ribbon fades out quickly as the book opens, stays out while it's open, and fades back in
//     only once the book is home and closed: on a shelf, and on the hero (the 3D book at 1440).
//
// On a production build (vite preview), as members get it: React's development double-run of effects is not there.
//
//   TROVE_API_PORT=8000 TROVE_SESSION=<token of a member who isn't these books' author> \
//     npm --prefix web run test:wishlist-motion
//
// Bookmarks are cleared before and after. Exits 1 when any check fails.

import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium, webkit } from "playwright-core";
import { build, preview } from "vite";

const token = process.env.TROVE_SESSION;
if (!token) throw new Error("Set TROVE_SESSION to a member's sign-in token.");
const CHROME = process.env.CHROME_PATH;
const engines = (process.env.ENGINES ?? "chromium,webkit").split(",");
const widths = (process.env.WIDTHS ?? "1440,390").split(",").map(Number);
// The most a glide may move the page in one frame; a jump is the whole shelf at once (300px and more).
const GLIDE_STEP = 48;

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const outDir = mkdtempSync(path.join(tmpdir(), "trove-wishlist-motion-"));
await build({ root, logLevel: "warn", build: { outDir, emptyOutDir: true } });
const PORT = Number(process.env.TROVE_PREVIEW_PORT ?? 4320);
const server = await preview({
  root,
  logLevel: "warn",
  build: { outDir },
  preview: { port: PORT, strictPort: true },
});
const origin = `http://localhost:${PORT}`;

let failed = 0;
function check(ok, what) {
  if (!ok) failed++;
  console.log(`${ok ? "ok  " : "FAIL"} ${what}`);
}

const api = (page, method, path) =>
  page.evaluate(
    async ([m, p]) => {
      const response = await fetch(`/api${p}`, { method: m, headers: { "X-Trove-CSRF": "1" } });
      return response.ok && m === "GET" ? response.json() : response.ok;
    },
    [method, path],
  );

async function clearBookmarks(page) {
  const { books } = await api(page, "GET", "/books/bookmarks");
  for (const book of books ?? []) await api(page, "DELETE", `/books/${book.id}/bookmark`);
}

/** Records every frame: the scroll, the page's height, each shelf's place on the document, the Wishlist's opacity,
 *  and the opacity of the ribbon on `window.__watch` (a cover). */
function record() {
  window.__frames = [];
  const tick = () => {
    const rows = [...document.querySelectorAll(".shelves > .shelf-row")];
    const wishlist = document.querySelector(".wishlist-shelf");
    const ribbon = window.__watch?.querySelector(".book-ribbon");
    window.__frames.push({
      t: performance.now(),
      y: scrollY,
      height: document.documentElement.scrollHeight,
      rows: rows.map((row) => Math.round(row.getBoundingClientRect().top + scrollY)),
      wishlist: wishlist ? Number(getComputedStyle(wishlist).opacity) : null,
      ribbon: ribbon ? Number(getComputedStyle(ribbon).opacity) : null,
      open: Boolean(document.querySelector("dialog[open]")),
      out: Boolean(window.__watch?.matches("[data-out], [data-reader-source]")),
    });
    window.__raf = requestAnimationFrame(tick);
  };
  tick();
}
const frames = (page) => page.evaluate(() => window.__frames.splice(0));

async function press(locator, mobile) {
  await (mobile ? locator.tap() : locator.click());
}

async function openAndWait(page, locator, mobile) {
  await press(locator, mobile);
  await page.waitForSelector("dialog[open] .bookmark-button:visible", { timeout: 20000 });
  await page.waitForTimeout(1600);
}

async function closeAndWait(page) {
  await page.keyboard.press("Escape");
  await page.waitForFunction(() => !document.querySelector("dialog[open]"), null, { timeout: 15000 });
  await page.waitForTimeout(1400);
}

async function run(browser, engine, width) {
  const at = `${engine} ${width}`;
  const mobile = width < 720;
  const context = await browser.newContext({
    viewport: { width, height: mobile ? 844 : 900 },
    isMobile: mobile && engine !== "webkit" ? true : undefined,
    hasTouch: mobile,
  });
  await context.addCookies([
    { name: "trove_session", value: token, domain: new URL(origin).hostname, path: "/" },
  ]);
  const page = await context.newPage();
  await page.goto(`${origin}/`);
  await clearBookmarks(page);
  await page.reload();
  await page.waitForSelector(".shelf-row .book-cover img", { timeout: 60000 });
  await page.waitForTimeout(1500);
  const before = await page.evaluate(() => document.documentElement.scrollHeight);

  // A book on the last shelf, with the page scrolled to its foot: where a shelf arriving or going would show most.
  const last = page.locator(".shelves > .shelf-row").last();
  let book = null;
  for (let index = 0; index < 5 && !book; index++) {
    const candidate = last.locator(".shelf-books > .book").nth(index);
    await page.evaluate(() => scrollTo(0, document.documentElement.scrollHeight));
    await page.waitForTimeout(300);
    await openAndWait(page, candidate, mobile);
    if (await page.locator("dialog[open] .bookmark-button:visible").count()) book = candidate;
    else await closeAndWait(page);
  }
  if (!book) {
    check(false, `${at}: no book to bookmark on the last shelf`);
    await context.close();
    return;
  }
  await book.evaluate((element) => {
    window.__watch = element;
  });
  await page.evaluate(record);

  // 1. Bookmarking adds the Wishlist with a fade, and nothing moves.
  await page.locator("dialog[open] .bookmark-button:visible").click();
  await page.waitForTimeout(900);
  let seen = await frames(page);
  const first = seen.findIndex((frame) => frame.wishlist !== null);
  check(first >= 0, `${at}: the Wishlist shelf arrives`);
  check(
    first >= 0 && seen[first].wishlist < 0.5,
    `${at}: it fades in (first frame at ${seen[first]?.wishlist?.toFixed(2)})`,
  );
  const steady = (list) =>
    list.every(
      (frame) => frame.y === list[0].y && JSON.stringify(frame.rows) === JSON.stringify(list[0].rows),
    );
  check(steady(seen), `${at}: arriving, the scroll and every shelf stay put`);

  // Closing: the ribbon comes in only once the book is home.
  await closeAndWait(page);
  seen = await frames(page);
  const home = seen.findIndex((frame) => !frame.out);
  check(home > 0, `${at}: the book comes home`);
  check(
    seen.slice(0, home).every((frame) => !frame.ribbon),
    `${at}: no ribbon while the book is open or flying home`,
  );
  check(
    home > 0 && seen[home].ribbon < 0.5 && seen.at(-1).ribbon === 1,
    `${at}: then the ribbon fades in (from ${seen[home]?.ribbon?.toFixed(2)} to ${seen.at(-1)?.ribbon})`,
  );

  // 2. Opening the bookmarked book lets the ribbon go quickly.
  await page.evaluate(() => scrollTo(0, document.documentElement.scrollHeight));
  await page.waitForTimeout(400);
  await frames(page);
  await press(book, mobile);
  await page.waitForSelector("dialog[open] .bookmark-button:visible", { timeout: 20000 });
  await page.waitForTimeout(300);
  seen = await frames(page);
  const pressed = seen.findIndex((frame) => frame.out);
  const gone = seen.findIndex((frame, index) => index >= pressed && frame.ribbon === 0);
  check(
    pressed >= 0 && gone >= 0 && seen[gone].t - seen[pressed].t <= 160,
    `${at}: opening, the ribbon is gone within ${Math.round((seen[gone]?.t ?? 0) - (seen[pressed]?.t ?? 0))}ms`,
  );
  check(pressed >= 0 && seen[pressed].ribbon > 0, `${at}: it fades rather than vanishing`);
  await page.waitForTimeout(1600);

  // 3. Taking off the last bookmark: held while the book is open, then fades and closes up without a jump.
  const scrolled = await page.evaluate(() => scrollY);
  await page.locator("dialog[open] .bookmark-button:visible").click();
  await page.waitForTimeout(700);
  seen = await frames(page);
  check(
    seen.every((frame) => frame.wishlist === 1 && frame.y === scrolled),
    `${at}: while the book is open, the Wishlist keeps its place and the page doesn't move`,
  );
  await closeAndWait(page);
  await page.waitForTimeout(600);
  seen = await frames(page);
  const leaving = seen.filter((frame) => frame.wishlist !== null);
  check(
    leaving.some((frame) => frame.wishlist > 0 && frame.wishlist < 1),
    `${at}: the Wishlist fades out`,
  );
  check(seen.at(-1).wishlist === null, `${at}: and goes`);
  console.log(seen.map((f) => `${Math.round(f.t)}:${Math.round(f.y)}:${f.wishlist?.toFixed(2)}`).join(" "));
  let biggest = 0;
  for (let index = 1; index < seen.length; index++)
    biggest = Math.max(biggest, Math.abs(seen[index].y - seen[index - 1].y));
  check(biggest <= GLIDE_STEP, `${at}: no jump as it goes (largest step ${Math.round(biggest)}px)`);
  check(
    seen.every((frame) => JSON.stringify(frame.rows) === JSON.stringify(seen[0].rows)),
    `${at}: every shelf above keeps its place on the page`,
  );
  check(
    seen.at(-1).height === before,
    `${at}: the page is as long as before (${seen.at(-1).height} vs ${before})`,
  );

  // 4. The hero's book (the 3D book on a wide screen): its ribbon goes as it opens and comes back once closed.
  const pick =
    (await api(page, "GET", "/discovery/recommendation"))?.book ??
    (await api(page, "GET", "/discovery/pick"))?.book;
  if (pick?.id) {
    await api(page, "PUT", `/books/${pick.id}/bookmark`);
    await page.reload();
    await page.waitForSelector(".shelf-row .book-cover img", { timeout: 60000 });
    await page.waitForTimeout(1500);
    const hero = mobile
      ? page.locator(".feature-book button.book, .feature button.book").first()
      : page.locator(".sh-hero-book").first();
    const cover = mobile ? hero : hero.locator(".b3-front .book");
    if ((await hero.count()) && (await cover.locator(".book-ribbon").count())) {
      await cover.evaluate((element) => {
        window.__watch = element;
      });
      await page.evaluate(record);
      await press(hero, mobile);
      await page.waitForSelector("dialog[open]", { timeout: 20000 });
      await page.waitForTimeout(1600);
      seen = await frames(page);
      const start = seen.findIndex((frame) => frame.out);
      const out = seen.findIndex((frame, index) => index >= start && frame.ribbon === 0);
      check(
        start >= 0 && out >= 0 && seen[out].t - seen[start].t <= 160,
        `${at}: the hero's ribbon goes as it opens (${Math.round((seen[out]?.t ?? 0) - (seen[start]?.t ?? 0))}ms)`,
      );
      await closeAndWait(page);
      await page.waitForTimeout(800);
      seen = await frames(page);
      console.log(
        seen
          .map((f) => `${Math.round(f.t)}:${f.out ? "o" : "-"}${f.open ? "D" : ""}:${f.ribbon?.toFixed(2)}`)
          .join(" "),
      );
      const back = seen.findIndex((frame) => !frame.out);
      check(
        back > 0 && seen.slice(0, back).every((frame) => !frame.ribbon),
        `${at}: the hero's stays out until closed`,
      );
      check(seen.at(-1).ribbon === 1, `${at}: and comes back`);
    } else check(false, `${at}: the hero's book shows no ribbon`);
  } else console.log(`skip ${at}: no hero book`);

  await clearBookmarks(page);
  await context.close();
}

for (const engine of engines) {
  const browser =
    engine === "webkit" ? await webkit.launch() : await chromium.launch({ executablePath: CHROME });
  for (const width of widths) await run(browser, engine, width);
  await browser.close();
}
await server.close();
rmSync(outDir, { recursive: true, force: true });
console.log(failed ? `${failed} failed` : "all passed");
process.exit(failed ? 1 : 0);
