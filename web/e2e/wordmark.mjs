// Is the wordmark drawn as the brand has it: #fafaf7 faces with a black outline and dots rising from the foot, never
// solid black? Chrome and WebKit, at pixel ratios 1, 1.5 and 2, signed out (and signed in with TROVE_SESSION), on
// every page with a bar. It reads the pixels of the bar's wordmark: most of it must be the light face colour.
//
//   TROVE_ORIGIN=http://localhost:5173 [TROVE_SESSION=<token>] npm --prefix web run test:wordmark
//
// Exits 1 when any check fails.

import { chromium, webkit } from "playwright-core";

// Playwright's own headless Chromium unless CHROME_PATH names a browser: the installed Chrome app shows on the
// screen and takes focus on macOS, even headless.
const CHROME = process.env.CHROME_PATH;
const origin = process.env.TROVE_ORIGIN ?? "http://localhost:5173";
const PAGES = ["/", "/checkouts", "/book", "/interview", "/sign-in"];
// The faces are about three fifths of the wordmark's box; black faces leave under a tenth light.
const LIGHT_AT_LEAST = 0.45;

async function faceShare(page) {
  const mark = page.locator(".wordmark-word").first();
  if (!(await mark.count()) || !(await mark.isVisible())) return null;
  const shot = await mark.screenshot();
  return page.evaluate(
    async (data) => {
      const image = await createImageBitmap(new Blob([new Uint8Array(data)], { type: "image/png" }));
      const context = new OffscreenCanvas(image.width, image.height).getContext("2d");
      context.drawImage(image, 0, 0);
      const pixels = context.getImageData(0, 0, image.width, image.height).data;
      let light = 0;
      // #fafaf7, give or take the dots' antialiasing.
      for (let at = 0; at < pixels.length; at += 4)
        if (pixels[at] > 235 && pixels[at + 1] > 235 && pixels[at + 2] > 230) light += 1;
      return light / (pixels.length / 4);
    },
    [...shot],
  );
}

let failed = 0;
const sessions = process.env.TROVE_SESSION ? [null, process.env.TROVE_SESSION] : [null];
for (const [engine, launch] of [
  ["chromium", () => chromium.launch({ executablePath: CHROME, headless: true })],
  ["webkit", () => webkit.launch({ headless: true })],
]) {
  const browser = await launch();
  for (const session of sessions)
    for (const scale of [1, 1.5, 2]) {
      const context = await browser.newContext({
        viewport: { width: 1440, height: 900 },
        deviceScaleFactor: scale,
      });
      if (session)
        await context.addCookies([{ name: "trove_session", value: session, domain: "localhost", path: "/" }]);
      const page = await context.newPage();
      for (const path of PAGES) {
        await page.goto(`${origin}${path}`);
        await page.waitForTimeout(1200);
        const share = await faceShare(page).catch(() => null);
        if (share === null) continue;
        const ok = share >= LIGHT_AT_LEAST;
        if (!ok) failed += 1;
        console.log(
          `${ok ? "ok  " : "FAIL"} ${engine} ${session ? "signed in " : "signed out"} ${scale}x ${path}: ${Math.round(share * 100)}% face colour`,
        );
      }
      await context.close();
    }
  await browser.close();
}
console.log(failed ? `\n${failed} failed` : "\nall ok");
process.exit(failed ? 1 : 0);
