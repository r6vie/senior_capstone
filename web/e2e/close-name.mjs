// The author's name doesn't move when a book closes onto its cover (Josef, 2026-12-09: "when the book closes after an
// animation the name on the title jumps down"). On a production build, in Chrome and WebKit at 1440 and 390, a book is
// opened from a shelf and from the hero and closed with Close; every frame records where the name's letters are, on
// the flying cover and on the shelf's. The name on the close's last frame and on the cover after the handoff must
// match to within 1px. On a wide screen the cover must also land with the book's own outline and no depth showing:
// the outline came out thicker, with a black band down one side, and both vanished at the handoff (2026-12-10).
//
//   TROVE_API_PORT=8000 TROVE_SESSION=<token> npm --prefix web run test:close-name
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
const widths = (process.env.WIDTHS ?? "1440,390").split(",").map(Number);

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const outDir = mkdtempSync(path.join(tmpdir(), "trove-close-name-"));
await build({ root, logLevel: "warn", build: { outDir, emptyOutDir: true } });
const PORT = Number(process.env.TROVE_PREVIEW_PORT ?? 4321);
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

/** Records the letters of the flying cover's name and of the shelf cover's (window.__cover), every frame. */
function record() {
  const letters = (element) => {
    if (!element) return null;
    const rects = [];
    const walk = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
    for (let node = walk.nextNode(); node; node = walk.nextNode()) {
      const range = document.createRange();
      range.selectNodeContents(node);
      rects.push(...[...range.getClientRects()].filter((rect) => rect.width > 0));
    }
    if (!rects.length) return null;
    return [Math.min(...rects.map((r) => r.left)), Math.min(...rects.map((r) => r.top))];
  };
  // The desktop cover's outline as drawn across and down, and how much of what gives the flying book depth still shows.
  const outline = (front) => {
    if (!front?.offsetWidth) return null;
    const box = front.getBoundingClientRect();
    const edge = getComputedStyle(front, "::after");
    const scale = new DOMMatrix(edge.transform);
    const line = Number.parseFloat(edge.borderLeftWidth);
    return [
      line * scale.a * (box.width / front.offsetWidth),
      line * scale.d * (box.height / front.offsetHeight),
    ];
  };
  const depth = () =>
    Math.max(
      0,
      ...[
        ...document.querySelectorAll(".br-board, .br-block, .br-edge, .br-cover-rim, .br-static.br-right"),
      ].map((each) => Number(getComputedStyle(each).opacity)),
    );
  window.__frames = [];
  const tick = () => {
    window.__frames.push({
      fly: letters(document.querySelector(".br-cover-type > span, .pr-leaf-type .book-author")),
      rest: letters(window.__cover.querySelector(".book-author")),
      open: Boolean(document.querySelector("dialog[open]")),
      outline: outline(document.querySelector(".br-cover-front")),
      line: Number.parseFloat(getComputedStyle(window.__cover.querySelector(".book-cover")).borderLeftWidth),
      depth: depth(),
    });
    requestAnimationFrame(tick);
  };
  tick();
}

async function run(browser, engine, width, where) {
  const at = `${engine} ${width} ${where}`;
  const mobile = width < 720;
  const context = await browser.newContext({
    viewport: { width, height: mobile ? 844 : 900 },
    isMobile: mobile && engine !== "webkit" ? true : undefined,
    hasTouch: mobile,
  });
  await context.addCookies([{ name: "trove_session", value: token, domain: "localhost", path: "/" }]);
  const page = await context.newPage();
  await page.goto(`${origin}/`);
  await page.waitForSelector(".shelf-row .book-cover img", { timeout: 60000 });
  await page.waitForTimeout(1500);
  const hero3d = where === "hero" && !mobile;
  const opener =
    where === "shelf"
      ? page.locator(".shelves > .shelf-row").first().locator(".shelf-books > .book").nth(1)
      : hero3d
        ? page.locator(".sh-hero-book").first()
        : page.locator(".feature button.book").first();
  if (!(await opener.count())) {
    console.log(`skip ${at}: no such book`);
    await context.close();
    return;
  }
  const cover = hero3d ? opener.locator(".b3-front .book") : opener;
  await opener.scrollIntoViewIfNeeded();
  await page.waitForTimeout(400);
  await cover.evaluate((element) => {
    window.__cover = element;
  });
  if (mobile) await opener.tap();
  else await opener.click({ force: hero3d });
  await page.waitForSelector("dialog[open]", { timeout: 20000 });
  await page.waitForTimeout(2200);
  await page.evaluate(record);
  await page.locator("dialog[open]").getByRole("button", { name: /close/i }).first().click();
  await page.waitForFunction(() => !document.querySelector("dialog[open]"), null, { timeout: 15000 });
  await page.waitForTimeout(300);
  const frames = await page.evaluate(() => window.__frames);
  const last = frames.findLastIndex((frame) => frame.fly);
  const after = frames.slice(last + 1).find((frame) => frame.rest && !frame.open);
  if (last < 0 || !after) check(false, `${at}: the close was seen`);
  else {
    const across = after.rest[0] - frames[last].fly[0];
    const down = after.rest[1] - frames[last].fly[1];
    check(
      Math.abs(across) <= 1 && Math.abs(down) <= 1,
      `${at}: the name stays put at the handoff (${across.toFixed(1)}px across, ${down.toFixed(1)}px down)`,
    );
    const end = frames[last];
    if (end.outline) {
      check(
        end.outline.every((width) => Math.abs(width - end.line) <= 0.15),
        `${at}: the outline lands as thick as the book's (${end.outline.map((w) => w.toFixed(2)).join(" x ")}px, ${end.line}px)`,
      );
      check(end.depth <= 0.35, `${at}: it lands flat (its depth at ${end.depth.toFixed(2)} opacity)`);
    }
  }
  await context.close();
}

for (const engine of engines) {
  const browser =
    engine === "webkit" ? await webkit.launch() : await chromium.launch({ executablePath: CHROME });
  for (const width of widths) for (const where of ["shelf", "hero"]) await run(browser, engine, width, where);
  await browser.close();
}
await server.close();
rmSync(outDir, { recursive: true, force: true });
console.log(failed ? `${failed} failed` : "all passed");
process.exit(failed ? 1 : 0);
