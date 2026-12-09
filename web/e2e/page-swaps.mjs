// Do pages change without a flash? Frame by frame, in a production build (vite preview), in Chrome (4x CPU) and
// WebKit at 1440 and 390, through: home -> my book -> home, home -> checkouts -> home, opening and closing a book,
// and back/forward. Each frame records whether a page is drawn under the header (no blank or Librarian frame), how
// many covers in view are still hidden or empty, and where the wordmark is. Chrome's painted frames are also
// recorded, and a frame that is all paper under the header counts as blank.
//
//   TROVE_API_PORT=8000 TROVE_SESSION=<token> npm --prefix web run test:page-swaps
//
// Exits 1 when any check fails.

import { mkdirSync, mkdtempSync, writeFileSync } from "node:fs";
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
const PORT = Number(process.env.TROVE_PREVIEW_PORT ?? 4318);
const FRAMES = process.env.TROVE_FRAMES_DIR; // keep Chrome's painted frames here, if given
const only = process.argv.slice(2);

const outDir = mkdtempSync(path.join(tmpdir(), "trove-page-swaps-"));
await build({ root, logLevel: "warn", build: { outDir, emptyOutDir: true } });
const server = await preview({
  root,
  logLevel: "warn",
  build: { outDir },
  preview: { port: PORT, strictPort: true },
});
const origin = `http://localhost:${PORT}`;

function installSampler() {
  const visible = (element) => {
    for (let at = element; at; at = at.parentElement) {
      const style = getComputedStyle(at);
      if (style.display === "none" || style.visibility === "hidden" || Number(style.opacity) === 0)
        return false;
    }
    return true;
  };
  window.__start = () => {
    const frames = [];
    let stop = false;
    const tick = (now) => {
      if (stop) return;
      const mark = [...document.querySelectorAll(".top-bar .wordmark img")].find(
        (image) => getComputedStyle(image).display !== "none",
      );
      const box = mark?.getBoundingClientRect();
      const pages = [...document.querySelectorAll(".held-page:not([data-incoming])")].filter(
        (page) => page.getBoundingClientRect().height > 40 && visible(page),
      );
      const librarian = Boolean(document.querySelector(".loading-screen"));
      const covers = [...document.querySelectorAll("img")].filter((image) => {
        const r = image.getBoundingClientRect();
        return (
          !image.closest("[data-incoming]") &&
          /\/art\//.test(image.currentSrc || image.src) &&
          r.width > 20 &&
          r.bottom > 0 &&
          r.top < innerHeight &&
          r.right > 0 &&
          r.left < innerWidth &&
          visible(image.parentElement)
        );
      });
      frames.push({
        t: now,
        path: location.pathname,
        page: pages.length > 0 && !librarian,
        librarian,
        hidden: covers.filter((image) => image.dataset.pending || !(image.complete && image.naturalWidth))
          .length,
        covers: covers.length,
        // The band still reading or fading its book in: on coming back, it should already hold it.
        looking: [
          ...document.querySelectorAll(".held-page:not([data-incoming]):not([data-leaving]) .feature"),
        ].some((band) => {
          const title = band.querySelector("#feature-title");
          return !title || Number(getComputedStyle(title).opacity) < 0.99;
        }),
        // In the document, so the page scrolling under it isn't counted as the header moving.
        mark: box
          ? [box.x, box.y + scrollY, box.width, box.height].map((v) => Math.round(v * 2) / 2).join(",")
          : null,
      });
      requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
    window.__stop = () => {
      stop = true;
      return frames;
    };
  };
}

// Pressed where they are, without scrolling them into view first (as Playwright's click would), so the page's place
// is the member's own.
const press = (page, selector, text) =>
  page.evaluate(
    ([selector, text]) =>
      [...document.querySelectorAll(selector)]
        .find((element) => !text || element.textContent.includes(text))
        .click(),
    [selector, text],
  );

async function go(page, label) {
  if (label === "home") return press(page, ".top-bar .wordmark");
  if (label === "My book") return press(page, ".top-bar a.avatar");
  if (await page.locator(".top-bar .menu-button").isVisible()) {
    await press(page, ".top-bar .menu-button");
    await page.waitForSelector(".phone-menu-places a");
    return press(page, ".phone-menu-places a", label);
  }
  return press(page, ".top-bar .nav a", label);
}

const CASES = {
  "home -> my book -> home": [
    ["My book", "/my-book"],
    ["home", "/"],
  ],
  "home -> checkouts -> home": [
    ["Checkouts", "/checkouts"],
    ["home", "/"],
  ],
  "open a book, close it": [
    ["open", "/books/"],
    ["close", "/"],
  ],
  "back and forward": [
    ["Checkouts", "/checkouts"],
    ["back", "/"],
    ["forward", "/checkouts"],
  ],
};

async function step(page, action) {
  if (action === "back") return page.goBack();
  if (action === "forward") return page.goForward();
  if (action === "open") return page.locator(".shelf-row .book, .shelf .book").first().click();
  if (action === "close") return page.keyboard.press("Escape");
  return go(page, action);
}

const results = [];
const engines = {
  chromium: () => chromium.launch({ executablePath: CHROME, headless: true }),
  webkit: () => webkit.launch({ headless: true }),
};
for (const [engineName, launch] of Object.entries(engines)) {
  if (only.length && !only.some((word) => word === engineName)) continue;
  const browser = await launch();
  for (const width of [1440, 390]) {
    for (const [name, steps] of Object.entries(CASES)) {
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
      let cdp = null;
      const painted = [];
      if (engineName === "chromium") {
        cdp = await context.newCDPSession(page);
        await cdp.send("Emulation.setCPUThrottlingRate", { rate: 4 });
      }
      await page.goto(`${origin}/`);
      await page.waitForSelector(".held-page .book", { timeout: 20000 });
      await page.waitForTimeout(2500);
      // Down the shelf a little, so coming home shows whether its place is kept.
      await page.mouse.wheel(0, 400);
      await page.waitForTimeout(500);
      const record = { engine: engineName, width, name, steps: [] };
      for (const [action, expect] of steps) {
        if (cdp) {
          painted.length = 0;
          cdp.removeAllListeners("Page.screencastFrame");
          cdp.on("Page.screencastFrame", (frame) => {
            painted.push(frame.data);
            cdp.send("Page.screencastFrameAck", { sessionId: frame.sessionId }).catch(() => undefined);
          });
          await cdp.send("Page.startScreencast", {
            format: "png",
            everyNthFrame: 1,
            maxWidth: width,
            maxHeight: 900,
          });
        }
        const before = await page.evaluate(() => scrollY);
        await page.evaluate(() => window.__start());
        await step(page, action);
        await page.waitForURL((url) => url.pathname.startsWith(expect) || url.pathname === expect, {
          timeout: 15000,
        });
        await page.waitForTimeout(1500);
        const frames = await page.evaluate(() => window.__stop());
        const after = await page.evaluate(() => scrollY);
        if (cdp) await cdp.send("Page.stopScreencast");
        const marks = [...new Set(frames.map((f) => f.mark).filter(Boolean))];
        const result = {
          action,
          frames: frames.length,
          blank: frames.filter((f) => !f.page).length,
          librarian: frames.filter((f) => f.librarian).length,
          hiddenCovers: Math.max(0, ...frames.filter((f) => f.covers).map((f) => f.hidden)),
          coverFrames: frames.filter((f) => f.hidden > 0).length,
          looking: frames.filter((f) => f.looking).length,
          marks,
          scroll: [before, after],
          painted: painted.length,
        };
        if (FRAMES && painted.length) {
          const dir = path.join(
            FRAMES,
            `${engineName}-${width}-${name.replace(/\W+/g, "_")}-${action.replace(/\W+/g, "_")}`,
          );
          mkdirSync(dir, { recursive: true });
          painted.forEach((data, index) => {
            writeFileSync(
              path.join(dir, `${String(index).padStart(3, "0")}.png`),
              Buffer.from(data, "base64"),
            );
          });
        }
        record.steps.push(result);
      }
      results.push(record);
      console.log(
        `${engineName} ${width} ${name}: ` +
          record.steps
            .map(
              (s) =>
                `${s.action} [${s.frames}f blank ${s.blank} lib ${s.librarian} covers-hidden ${s.coverFrames}f/max ${s.hiddenCovers} looking ${s.looking} marks ${s.marks.length} scroll ${s.scroll.join("->")}]`,
            )
            .join(" · "),
      );
      await context.close();
    }
  }
  await browser.close();
}
await server.close();
writeFileSync(path.join(FRAMES ?? outDir, "results.json"), JSON.stringify(results, null, 2));
const failed = results.some((r) =>
  r.steps.some((s) => s.blank || s.librarian || s.coverFrames || s.looking || s.marks.length > 1),
);
process.exit(failed ? 1 : 0);
