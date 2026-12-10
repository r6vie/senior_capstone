// The library's theme shelves (Josef, 2026-12-09): on a production build, in Chrome and WebKit at 1440 and 390, the
// library's rows run Recently added, the theme shelves in /discovery/shelves order, the partner shelves, and the
// Wishlist last when there is one. Each theme row holds that shelf's books, by title.
//
//   TROVE_API_PORT=8300 npm --prefix web run test:theme-shelves
//
// Runs as a visitor. With TROVE_SESSION set to a member's sign-in token it runs as that member, so a Wishlist shows
// if they have one. Needs tagged books (scripts/tag_books.py). Exits 1 when any check fails.

import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium, webkit } from "playwright-core";
import { build, preview } from "vite";

const SIX = [
  "Changing course",
  "Health and medicine",
  "Making physical things",
  "Leading a team",
  "When it goes wrong",
  "Getting a yes",
];
const token = process.env.TROVE_SESSION;
const CHROME = process.env.CHROME_PATH;
const engines = (process.env.ENGINES ?? "chromium,webkit").split(",");
const widths = (process.env.WIDTHS ?? "1440,390").split(",").map(Number);

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const outDir = mkdtempSync(path.join(tmpdir(), "trove-theme-shelves-"));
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

const get = (page, p) =>
  page.evaluate(async (url) => {
    const response = await fetch(`/api${url}`);
    return response.ok ? response.json() : null;
  }, p);

async function run(browser, engine, width) {
  const at = `${engine} ${width}`;
  const mobile = width < 720;
  const context = await browser.newContext({
    viewport: { width, height: mobile ? 844 : 900 },
    isMobile: mobile && engine !== "webkit" ? true : undefined,
    hasTouch: mobile,
  });
  if (token)
    await context.addCookies([{ name: "trove_session", value: token, domain: "localhost", path: "/" }]);
  const page = await context.newPage();
  await page.goto(`${origin}/`);
  const themes = (await get(page, "/discovery/shelves"))?.shelves ?? [];
  const partners = (await get(page, "/books/partner-shelves"))?.shelves ?? [];
  check(themes.length > 0, `${at}: the API has theme shelves (tagged books)`);
  check(
    themes.every(
      (theme, i) =>
        SIX.includes(theme.title) && (i === 0 || SIX.indexOf(themes[i - 1].title) < SIX.indexOf(theme.title)),
    ),
    `${at}: only the six themes, in their order (${themes.map((t) => t.title).join(", ")})`,
  );

  const rows = page.locator(".shelves section.shelf-row");
  await page
    .getByRole("heading", { name: themes.at(-1)?.title ?? "Recently added" })
    .first()
    .waitFor({ timeout: 30000 });
  if (partners.length)
    await page
      .getByRole("heading", { name: partners.at(-1).title })
      .first()
      .waitFor({ timeout: 30000 });
  const names = [];
  for (const row of await rows.all())
    names.push((await row.getByRole("heading").first().textContent())?.trim());
  const wishlist = names.at(-1) === "Wishlist" ? ["Wishlist"] : [];
  const expected = [
    "Recently added",
    ...themes.map((t) => t.title),
    ...partners.map((p) => p.title),
    ...wishlist,
  ];
  check(JSON.stringify(names) === JSON.stringify(expected), `${at}: rows in order: ${names.join(" | ")}`);
  check(!names.includes("Starting over"), `${at}: no old sample shelf`);

  for (const theme of themes) {
    const row = page.locator(".shelves section.shelf-row", {
      has: page.getByRole("heading", { name: theme.title }),
    });
    const labels = await row
      .locator("[aria-label]")
      .evaluateAll((found) => found.map((element) => element.getAttribute("aria-label")));
    const shown = theme.books.filter((book) =>
      labels.some((label) => label?.startsWith(`${book.title}, by`)),
    );
    check(
      shown.length === theme.books.length,
      `${at}: "${theme.title}" holds its ${theme.books.length} books by title (${shown.length} found)`,
    );
  }
  await page.screenshot({
    path: path.join(tmpdir(), `trove-theme-shelves-${engine}-${width}.png`),
    fullPage: true,
  });
  await context.close();
}

try {
  for (const engine of engines) {
    const browser =
      engine === "webkit" ? await webkit.launch() : await chromium.launch({ executablePath: CHROME });
    for (const width of widths) await run(browser, engine, width);
    await browser.close();
  }
} finally {
  await server.close();
  rmSync(outDir, { recursive: true, force: true });
}
console.log(failed ? `${failed} failed` : "all passed");
process.exit(failed ? 1 : 0);
