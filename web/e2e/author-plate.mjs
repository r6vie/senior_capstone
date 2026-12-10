// The author's plate holds its longest words without pushing anything off the page (Josef, 2026-12-10: more room for
// the text, less height). On a production build, in Chrome and WebKit at 1440 and 1280x720, a book is opened with the
// book's answer from the API swapped for the long case: a 300-character summary, three 24-character topics and, on an
// unclaimed book, two long sources. The left page must not scroll, so what is under the plate stays on screen, and the
// sources must be one line.
//
//   TROVE_API_PORT=8000 npm --prefix web run test:author-plate
//
// Exits 1 when any check fails.

import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium, webkit } from "playwright-core";
import { build, preview } from "vite";

const CHROME = process.env.CHROME_PATH;
const engines = (process.env.ENGINES ?? "chromium,webkit").split(",");

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const outDir = mkdtempSync(path.join(tmpdir(), "trove-author-plate-"));
await build({ root, logLevel: "warn", build: { outDir, emptyOutDir: true } });
const PORT = Number(process.env.TROVE_PREVIEW_PORT ?? 4325);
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

const SUMMARY = "I ran the night shift at a rural clinic and learned what charts never record. "
  .repeat(5)
  .slice(0, 300);
const TOPICS = ["Working the night shifts", "Rural clinic triage call", "Talking to worried folks"];
const SOURCES = [
  { name: "Weatherhead School of Management News", url: "https://example.com/a", year: 2019 },
  { name: "The Case Western Reserve Alumni Magazine", url: "https://example.com/b", year: 2020 },
];

for (const engine of engines) {
  const browser =
    engine === "webkit" ? await webkit.launch() : await chromium.launch({ executablePath: CHROME });
  for (const [width, height] of [
    [1440, 900],
    [1280, 720],
  ]) {
    for (const unclaimed of [false, true]) {
      const at = `${engine} ${width}x${height} ${unclaimed ? "unclaimed" : "member's"} book`;
      const context = await browser.newContext({ viewport: { width, height } });
      const page = await context.newPage();
      await page.route(/\/api\/books\/(?!shelf)[^/?]+(\?.*)?$/, async (route) => {
        const response = await route.fetch();
        const book = await response.json();
        await route.fulfill({
          response,
          json: {
            ...book,
            blurb: SUMMARY,
            ask_me_about: TOPICS,
            can_check_out: !unclaimed,
            source_note: unclaimed ? SOURCES : null,
          },
        });
      });
      await page.goto(`${origin}/`);
      await page.waitForSelector(".shelf-row .book-cover img", { timeout: 60000 });
      await page.waitForTimeout(1200);
      await page.locator(".shelves > .shelf-row").first().locator(".shelf-books > .book").first().click();
      await page.waitForSelector("dialog[open] .br-static .bp-summary", { timeout: 20000 });
      await page.waitForTimeout(2000);
      const seen = await page.evaluate(() => {
        const side = document.querySelector("dialog[open] .br-static .br-plate-side");
        const source = side.querySelector(".bp-source");
        return {
          summary: side.querySelector(".bp-summary").textContent.length,
          measure: side.querySelector(".bp-summary").offsetWidth,
          scrolls: side.scrollHeight - side.clientHeight,
          lines:
            source &&
            Math.round((source.clientHeight - 8) / Number.parseFloat(getComputedStyle(source).lineHeight)),
        };
      });
      check(seen.summary === SUMMARY.length, `${at}: the long case is on the page`);
      check(seen.measure >= 400, `${at}: the summary has room (${seen.measure}px)`);
      check(seen.scrolls <= 0, `${at}: nothing runs off the page (${seen.scrolls}px over)`);
      if (unclaimed) check(seen.lines === 1, `${at}: the sources are one line (${seen.lines})`);
      await context.close();
    }
  }
  await browser.close();
}
await server.close();
rmSync(outDir, { recursive: true, force: true });
console.log(failed ? `${failed} failed` : "all passed");
process.exit(failed ? 1 : 0);
