// The gutter rule keeps its width through a page turn (Josef, 2026-12-10: going forward, "the line border in the
// center of the book gets thicker during the page flip and then jumps back to thin when it settles"). On a production
// build, in Chrome and WebKit at 1440, a book is opened and turned forward and back, each turn held at its first and
// last frame. Every page printed on a strip of the turning leaf, where that strip lies flat over the spread, must sit
// exactly where the page it matches lies: a pixel out, and its spine rule shows beside the static one, twice as wide.
//
//   TROVE_API_PORT=8000 TROVE_SESSION=<token> npm --prefix web run test:page-turn
//
// Exits 1 when any check fails.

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

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const outDir = mkdtempSync(path.join(tmpdir(), "trove-page-turn-"));
await build({ root, logLevel: "warn", build: { outDir, emptyOutDir: true } });
const PORT = Number(process.env.TROVE_PREVIEW_PORT ?? 4323);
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

/** Presses a corner and holds the turn at `time`: how far, across, the leaf's pages on `side` sit from the static
 *  page there, the worst of the strips. The turn's own timer is stopped, so it never settles under the measure. */
async function heldTurn(page, corner, time) {
  return page.evaluate(
    async ({ corner, time }) => {
      const book = document.querySelector(".br-book");
      const timer = window.setTimeout;
      window.setTimeout = () => 0;
      document.querySelector(`.br-static ${corner}`).click();
      for (let tries = 0; tries < 100 && !book.querySelector(".br-leaf"); tries++)
        await new Promise((done) => requestAnimationFrame(done));
      window.setTimeout = timer;
      const leaf = book.querySelector(".br-leaf");
      const animations = leaf.getAnimations({ subtree: true });
      for (const animation of animations) {
        animation.pause();
        animation.currentTime = time;
      }
      await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)));
      // Flat at either end: forward starts over the right page (its fronts show), and ends over the left (its backs).
      const forward = leaf.classList.contains("br-leaf-forward");
      const start = time === 0;
      const side = forward === start ? "right" : "left";
      const face = start ? ".br-face:not(.br-face-back)" : ".br-face-back";
      const still = book.querySelector(`.br-static.br-${side}`).getBoundingClientRect();
      const pages = [...leaf.querySelectorAll(`${face} > .br-page`)];
      return {
        side,
        pages: pages.length,
        off: Math.max(...pages.map((each) => Math.abs(each.getBoundingClientRect().left - still.left))),
      };
    },
    { corner, time },
  );
}

for (const engine of engines) {
  const browser =
    engine === "webkit" ? await webkit.launch() : await chromium.launch({ executablePath: CHROME });
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  await context.addCookies([{ name: "trove_session", value: token, domain: "localhost", path: "/" }]);
  const page = await context.newPage();
  const open = async () => {
    await page.goto(`${origin}/`);
    await page.waitForSelector(".shelf-row .book-cover img", { timeout: 60000 });
    await page.waitForTimeout(1200);
    await page.locator(".shelves > .shelf-row").first().locator(".shelf-books > .book").nth(1).click();
    await page.waitForSelector("dialog[open] .br-static .br-curl", { timeout: 20000 });
    await page.waitForTimeout(2200);
  };
  for (const [name, corner] of [
    ["forward", ".br-curl:not(.br-curl-back)"],
    ["back", ".br-curl-back"],
  ]) {
    for (const time of [0, 700]) {
      await open();
      // A turn back needs a spread behind it.
      if (name === "back") {
        await page.locator(".br-static .br-curl:not(.br-curl-back)").click();
        await page.waitForTimeout(1200);
      }
      const held = await heldTurn(page, corner, time);
      check(
        held.pages > 0 && held.off <= 0.25,
        `${engine} ${name} at ${time}ms: the leaf's ${held.side} page lies on the spread's (${held.off.toFixed(2)}px off)`,
      );
    }
  }
  await context.close();
  await browser.close();
}
await server.close();
rmSync(outDir, { recursive: true, force: true });
console.log(failed ? `${failed} failed` : "all passed");
process.exit(failed ? 1 : 0);
