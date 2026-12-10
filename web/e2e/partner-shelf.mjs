// The Veale Institute's partner shelf (Josef, 2026-12-09): on a production build, in Chrome and WebKit at 1440 and 390,
// the library shows a shelf titled exactly "From the Veale Institute", with its books and nothing else about the
// partner, after the other shelves and before the Wishlist, which stays last.
//
//   TROVE_API_PORT=8000 TROVE_SESSION=<token> npm --prefix web run test:partner-shelf
//
// Needs the Veale books seeded (scripts/seed_unclaimed.py docs/notes/veale-alumni/books --write). Bookmarks one book
// for the check and takes the bookmark off again. Exits 1 when any check fails.

import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium, webkit } from "playwright-core";
import { build, preview } from "vite";

const TITLE = "From the Veale Institute";
const token = process.env.TROVE_SESSION;
if (!token) throw new Error("Set TROVE_SESSION to a member's sign-in token.");
const CHROME = process.env.CHROME_PATH;
const engines = (process.env.ENGINES ?? "chromium,webkit").split(",");
const widths = (process.env.WIDTHS ?? "1440,390").split(",").map(Number);

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const outDir = mkdtempSync(path.join(tmpdir(), "trove-partner-shelf-"));
await build({ root, logLevel: "warn", build: { outDir, emptyOutDir: true } });
const PORT = Number(process.env.TROVE_PREVIEW_PORT ?? 4322);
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

async function run(browser, engine, width) {
  const at = `${engine} ${width}`;
  const mobile = width < 720;
  const context = await browser.newContext({
    viewport: { width, height: mobile ? 844 : 900 },
    isMobile: mobile && engine !== "webkit" ? true : undefined,
    hasTouch: mobile,
  });
  await context.addCookies([{ name: "trove_session", value: token, domain: "localhost", path: "/" }]);
  const page = await context.newPage();
  await page.goto(`${origin}/`);
  const { shelves } = await api(page, "GET", "/books/partner-shelves");
  const veale = shelves.find((shelf) => shelf.key === "veale");
  if (!veale) {
    check(false, `${at}: the Veale books are seeded`);
    await context.close();
    return;
  }
  // A Wishlist to stand before: one bookmark, unless the member already has some.
  const { books: marked } = await api(page, "GET", "/books/bookmarks");
  const added = marked.length ? null : veale.books[0].id;
  if (added) await api(page, "PUT", `/books/${added}/bookmark`);
  await page.reload();

  const shelf = page.locator(".shelves section.shelf-row", {
    has: page.getByRole("heading", { name: TITLE }),
  });
  await shelf.first().waitFor({ timeout: 30000 });
  check((await shelf.count()) === 1, `${at}: one shelf titled "${TITLE}"`);
  const heading = (await shelf.getByRole("heading").first().textContent())?.trim();
  check(heading === TITLE, `${at}: its title reads exactly "${TITLE}" (${JSON.stringify(heading)})`);
  check((await shelf.getAttribute("aria-label")) === TITLE, `${at}: the shelf is named by the title`);
  const books = await shelf.locator(".shelf-books > .book").count();
  check(books === veale.books.length, `${at}: it holds the partner's ${veale.books.length} books (${books})`);
  // Every shelf has its arrows and its dot-tone shade (.tone); anything more would be about the partner.
  const extra = await shelf.evaluate(
    (element) =>
      element.querySelectorAll("a, img:not(.book img), p, svg:not(.book svg):not(button svg):not(.tone)")
        .length,
  );
  check(extra === 0, `${at}: nothing else about the partner on it (${extra} other things)`);
  await page
    .locator(".shelves section.shelf-row", { has: page.getByRole("heading", { name: "Wishlist" }) })
    .waitFor({ timeout: 15000 })
    .catch(() => {});
  const names = await page
    .locator(".shelves section.shelf-row")
    .evaluateAll((rows) => rows.map((row) => row.getAttribute("aria-label")));
  check(
    names.at(-1) === "Wishlist" && names.at(-2) === TITLE,
    `${at}: it stands just before the Wishlist, which is last (${names.join(" | ")})`,
  );
  await shelf.scrollIntoViewIfNeeded();
  await page.screenshot({ path: path.join(tmpdir(), `trove-partner-shelf-${engine}-${width}.png`) });

  if (added) await api(page, "DELETE", `/books/${added}/bookmark`);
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
