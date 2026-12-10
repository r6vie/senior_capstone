// Does the bookmark work in the open book? At 1440 and 390, in Chrome and WebKit, on a production build (vite
// preview): the bookmark button sits right of Ask to check out at its height and square; pressing it bookmarks the
// book (aria-pressed, the ribbon on the cover, a Wishlist shelf last of all); pressing it again takes it all away;
// a bookmark survives a reload; a visitor sees no bookmark button.
//
//   TROVE_API_PORT=8000 TROVE_SESSION=<token> node e2e/bookmarks.mjs [chromium|webkit]
//
// TROVE_SESSION, a member's sign-in token (not the author of the book it picks: their own book has no bookmark),
// is needed. Bookmarks are removed at the end of each run, so it can run again. Exits 1 when any check fails.

import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium, webkit } from "playwright-core";
import { build, preview } from "vite";

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, "..");
const CHROME = process.env.CHROME_PATH;
const PORT = Number(process.env.TROVE_PREVIEW_PORT ?? 4319);
const only = process.argv.slice(2);
if (!process.env.TROVE_SESSION) {
  console.log("Set TROVE_SESSION to a member's sign-in token.");
  process.exit(1);
}

const outDir = mkdtempSync(path.join(tmpdir(), "trove-bookmarks-"));
await build({ root, logLevel: "warn", build: { outDir, emptyOutDir: true } });
const server = await preview({
  root,
  logLevel: "warn",
  build: { outDir },
  preview: { port: PORT, strictPort: true },
});
const origin = `http://localhost:${PORT}`;

/** Removes every bookmark of the signed-in member, through the API with the page's session cookie. */
const clearBookmarks = (page) =>
  page.evaluate(async () => {
    const headers = { "X-Trove-CSRF": "1" };
    const { books } = await (await fetch("/api/books/bookmarks", { headers })).json();
    for (const book of books ?? [])
      await fetch(`/api/books/${book.id}/bookmark`, { method: "DELETE", headers });
  });

const near = (a, b, within = 1) => Math.abs(a - b) <= within;
const box = async (locator) =>
  locator.evaluate((element) => {
    const { x, y, width, height } = element.getBoundingClientRect();
    return { x, y, width, height };
  });

async function newPage(browser, width, signedIn) {
  const mobile = width < 720;
  const context = await browser.newContext({
    viewport: { width, height: mobile ? 844 : 900 },
    deviceScaleFactor: 2,
    isMobile: mobile,
    hasTouch: mobile,
  });
  if (signedIn)
    await context.addCookies([
      { name: "trove_session", value: process.env.TROVE_SESSION, domain: "localhost", path: "/" },
    ]);
  const page = await context.newPage();
  await page.goto(`${origin}/`);
  await page.waitForSelector(".shelf-row .book-cover img", { timeout: 60_000 });
  await page.waitForTimeout(1000);
  return { context, page, mobile };
}

const press = (locator, mobile) => (mobile ? locator.tap() : locator.click());
const ask = (page) => page.locator("dialog[open] .ask-pair:visible").first();

/** Opens the n-th book of the first shelf row; returns its title label, or null when the book is the member's own. */
async function openBook(page, mobile, index) {
  // Covers are found again by their label, so the book must be the only one with it: a database can hold copies
  // with the same title and author (test books), which would be counted as this one. From `index` on, the first such.
  const row = page.locator(".shelf-row").first().locator(".shelf-books > .book");
  const unique = await page.evaluate((from) => {
    const label = (b) => (b.getAttribute("aria-label") ?? "").replace(/, on your wishlist$/, "");
    const all = [...document.querySelectorAll("button.book")].map(label);
    const first = [...document.querySelector(".shelf-row").querySelectorAll(".shelf-books > .book")];
    const at = first.findIndex((b, i) => i >= from && all.filter((l) => l === label(b)).length === 1);
    return at < 0 ? from : at;
  }, index);
  const book = row.nth(unique);
  const label = (await book.getAttribute("aria-label")).replace(/, on your wishlist$/, "");
  await book.scrollIntoViewIfNeeded();
  await page.waitForTimeout(400);
  await press(book, mobile);
  await page.waitForSelector("dialog[open]", { timeout: 15_000 });
  await page.waitForTimeout(2500);
  return label;
}

async function closeBook(page) {
  await page.keyboard.press("Escape");
  await page.waitForFunction(() => !document.querySelector("dialog[open]"), null, { timeout: 15_000 });
  await page.waitForTimeout(1200);
}

/** The cover buttons on the page for a book, by its label (with or without ", on your wishlist"). */
const covers = (page, label) => page.locator(`button.book[aria-label^="${label.replace(/"/g, '\\"')}"]`);

const shelfNames = (page) => page.locator(".shelves .shelf-row .shelf-name").allTextContents();

async function runCase(browser, width) {
  const failures = [];
  const check = (ok, message) => {
    if (!ok) failures.push(message);
  };
  const { context, page, mobile } = await newPage(browser, width, true);
  try {
    await clearBookmarks(page);
    await page.reload();
    await page.waitForSelector(".shelf-row .book-cover img", { timeout: 60_000 });
    await page.waitForTimeout(800);
    check(!(await shelfNames(page)).includes("Wishlist"), "a Wishlist shelf before any bookmark");

    // A book that is not the member's own: the first whose open page offers Ask and the bookmark.
    let label = null;
    for (let index = 0; index < 6 && !label; index += 1) {
      const name = await openBook(page, mobile, index);
      if (await page.locator("dialog[open] .bookmark-button:visible").count()) label = name;
      else await closeBook(page);
    }
    if (!label) return { failures: ["no shelf book with a bookmark button (all the member's own?)"] };

    const button = page.locator("dialog[open] .bookmark-button:visible");
    const pair = ask(page);
    const askButton = pair.locator("> :not(.bookmark)").first();
    check(
      (await button.getAttribute("aria-label")) === "Wishlist",
      "the bookmark button's name isn't Wishlist",
    );
    check((await button.getAttribute("aria-pressed")) === "false", "aria-pressed isn't false at first");
    check(
      (await page.getByRole("button", { name: "Wishlist", exact: true }).count()) === 1,
      "no button with the accessible name Wishlist",
    );

    // Sizes and places.
    const b = await box(button);
    const a = await box(askButton);
    check(near(b.height, a.height), `height: bookmark ${b.height.toFixed(2)} vs Ask ${a.height.toFixed(2)}`);
    check(near(b.width, b.height), `not square: ${b.width.toFixed(2)} x ${b.height.toFixed(2)}`);
    check(
      b.x >= a.x + a.width - 1,
      `bookmark (x ${b.x.toFixed(1)}) isn't right of Ask (right edge ${(a.x + a.width).toFixed(1)})`,
    );
    check(near(b.y, a.y), `tops differ: bookmark ${b.y.toFixed(2)} vs Ask ${a.y.toFixed(2)}`);

    // Bookmark it, once the book has finished opening (a press during the flight can land on the moving cover).
    await page
      .waitForFunction(
        () =>
          !document
            .getAnimations()
            .some(
              (animation) =>
                animation.playState === "running" &&
                animation.effect?.getTiming().iterations !== Number.POSITIVE_INFINITY,
            ),
        null,
        { timeout: 10_000 },
      )
      .catch(() => {});
    const put = page.waitForResponse((r) => r.url().includes("/bookmark") && r.request().method() === "PUT");
    await press(button, mobile);
    check((await put).status() === 204, "PUT /bookmark didn't answer 204");
    await page.waitForTimeout(500);
    check((await button.getAttribute("aria-pressed")) === "true", "aria-pressed isn't true after pressing");
    await closeBook(page);

    const marked = covers(page, label);
    check(
      (await marked.count()) >= 2,
      `the book isn't on the shelf and in Wishlist (${await marked.count()} covers)`,
    );
    for (const [i, cover] of (await marked.all()).entries()) {
      check(
        (await cover.getAttribute("aria-label")).endsWith(", on your wishlist"),
        `cover ${i}: label doesn't end ", on your wishlist"`,
      );
      check((await cover.locator("svg.book-ribbon").count()) === 1, `cover ${i}: no ribbon`);
    }
    let names = await shelfNames(page);
    check(names.at(-1) === "Wishlist", `shelves are ${names.join(" / ")}: Wishlist isn't last`);
    const row = page.locator(".shelves .shelf-row").last();
    check(
      (await row.locator(`button.book[aria-label^="${label.replace(/"/g, '\\"')}"]`).count()) === 1,
      "the Wishlist shelf doesn't hold the book",
    );

    // It stays through a reload.
    await page.reload();
    await page.waitForSelector(".shelf-row .book-cover img", { timeout: 60_000 });
    await page.waitForTimeout(1500);
    names = await shelfNames(page);
    check(names.at(-1) === "Wishlist", "after a reload there is no Wishlist shelf last");
    check(
      (await covers(page, label).locator("svg.book-ribbon").count()) >= 2,
      "after a reload the ribbon is gone",
    );

    // Open it from the Wishlist shelf and take the bookmark away again.
    const fromShelf = page.locator(".shelves .shelf-row").last().locator("button.book").first();
    await fromShelf.scrollIntoViewIfNeeded();
    await page.waitForTimeout(400);
    await press(fromShelf, mobile);
    await page.waitForSelector("dialog[open] .bookmark-button:visible", { timeout: 15_000 });
    await page.waitForTimeout(2500);
    const again = page.locator("dialog[open] .bookmark-button:visible");
    check((await again.getAttribute("aria-pressed")) === "true", "reopened: aria-pressed isn't true");
    const del = page.waitForResponse(
      (r) => r.url().includes("/bookmark") && r.request().method() === "DELETE",
    );
    await press(again, mobile);
    check((await del).status() === 204, "DELETE /bookmark didn't answer 204");
    await page.waitForTimeout(500);
    check((await again.getAttribute("aria-pressed")) === "false", "aria-pressed isn't false after removing");
    await closeBook(page);
    check(!(await shelfNames(page)).includes("Wishlist"), "the Wishlist shelf stays after removing");
    check((await page.locator("svg.book-ribbon").count()) === 0, "a ribbon stays after removing");
    check(
      (await covers(page, label).first().getAttribute("aria-label")) === label,
      "the cover's label still says bookmarked",
    );
  } finally {
    await clearBookmarks(page).catch(() => undefined);
    await context.close();
  }

  // A book that can't be checked out (an unclaimed one; none may be on the dev shelf, so the open book's answer says
  // so): no Ask to check out, only the worded Wishlist, which adds and removes it like the square one.
  const lone = await newPage(browser, width, true);
  try {
    await lone.page.route(/\/api\/books\/[^/?]+$/, async (route) => {
      if (route.request().method() !== "GET" || route.request().url().endsWith("/bookmarks"))
        return route.continue();
      const response = await route.fetch();
      const body = await response.json();
      await route.fulfill({ response, json: { ...body, unclaimed: true, can_check_out: false } });
    });
    let label = null;
    for (let index = 0; index < 6 && !label; index += 1) {
      const name = await openBook(lone.page, lone.mobile, index);
      if (await lone.page.locator("dialog[open] .bookmark-worded:visible").count()) label = name;
      else await closeBook(lone.page);
    }
    check(Boolean(label), "unclaimed: no book showed the worded Wishlist");
    if (label) {
      const dialog = lone.page.locator("dialog[open]");
      check(
        (await dialog.getByRole("button", { name: "Ask to check out" }).count()) === 0 &&
          (await dialog.getByRole("link", { name: "Ask to check out" }).count()) === 0,
        "unclaimed: an Ask to check out is still there",
      );
      check((await dialog.locator(".button-primary:visible").count()) === 0, "unclaimed: a red button shows");
      const wish = dialog.locator(".bookmark-worded:visible");
      check(
        (await wish.textContent()).trim().toLowerCase() === "wishlist",
        "unclaimed: the button doesn't say Wishlist",
      );
      const size = await box(wish);
      check(
        near(size.height, 48),
        `unclaimed: the button is ${size.height.toFixed(1)}px high, not the buttons' 48`,
      );
      check(
        (await wish.getAttribute("aria-pressed")) === "false",
        "unclaimed: aria-pressed isn't false at first",
      );
      const put = lone.page.waitForResponse(
        (r) => r.url().includes("/bookmark") && r.request().method() === "PUT",
      );
      await press(wish, lone.mobile);
      check((await put).status() === 204, "unclaimed: PUT /bookmark didn't answer 204");
      await lone.page.waitForTimeout(400);
      check(
        (await wish.getAttribute("aria-pressed")) === "true",
        "unclaimed: aria-pressed isn't true after pressing",
      );
      const fill = await wish.locator("svg").evaluate((svg) => getComputedStyle(svg).fill);
      check(fill !== "none", "unclaimed: the ribbon didn't fill");
      // Pressed again it comes off; a third press puts it back, for the shelf and the cover.
      for (const [method, pressed] of [
        ["DELETE", "false"],
        ["PUT", "true"],
      ]) {
        const sent = lone.page.waitForResponse(
          (r) => r.url().includes("/bookmark") && r.request().method() === method,
        );
        await press(wish, lone.mobile);
        check((await sent).status() === 204, `unclaimed: ${method} /bookmark didn't answer 204`);
        await lone.page.waitForTimeout(400);
        check(
          (await wish.getAttribute("aria-pressed")) === pressed,
          `unclaimed: aria-pressed isn't ${pressed}`,
        );
      }
      await closeBook(lone.page);
      check((await shelfNames(lone.page)).at(-1) === "Wishlist", "unclaimed: no Wishlist shelf last");
      check(
        (await covers(lone.page, label).locator("svg.book-ribbon").count()) > 0,
        "unclaimed: the cover has no ribbon",
      );
    }
  } finally {
    await clearBookmarks(lone.page).catch(() => undefined);
    await lone.context.close();
  }

  // A visitor has no bookmark button.
  const visitor = await newPage(browser, width, false);
  try {
    await openBook(visitor.page, visitor.mobile, 0);
    check(
      (await visitor.page.locator("dialog[open] .bookmark-button:visible").count()) === 0,
      "a visitor sees a bookmark button",
    );
  } finally {
    await visitor.context.close();
  }
  return { failures };
}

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
      const result = await runCase(browser, width).catch((error) => ({
        failures: [String(error).split("\n")[0]],
      }));
      if (result.failures.length) failed += 1;
      console.log(`${engine} ${width} · bookmarks: ${result.failures.length ? "FAIL" : "ok"}`);
      for (const line of result.failures) console.log(`    ${line}`);
    }
    await browser.close();
  }
} finally {
  server.httpServer.close();
  rmSync(outDir, { recursive: true, force: true });
}
process.exit(failed ? 1 : 0);
