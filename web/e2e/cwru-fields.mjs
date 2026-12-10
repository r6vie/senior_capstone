// City, Program and Class year on the welcome before the interview (board CwruFields, Josef 2026-12-09), in Chrome and
// WebKit at 1440×900, a short 1280×720 window and a 390×844 phone. Josef's condition: the extra height must not break
// the page. For each size it asserts, with the fields empty and then filled (and one focused):
//   - Start the interview is wholly inside the window, and nothing scrolls sideways;
//   - every field sits inside the card, and nothing in the card moves or grows as the fields are typed into;
//   - Class year keeps four digits only.
// It never presses Start, so the member stays at the welcome.
//
//   TROVE_ORIGIN=http://localhost:5173 TROVE_SESSION_WELCOME=<token of a member with no interview yet> \
//     npm --prefix web run test:cwru-fields
//
// Exits 1 when any check fails.

import { chromium, webkit } from "playwright-core";

const origin = process.env.TROVE_ORIGIN ?? "http://localhost:5173";
const token = process.env.TROVE_SESSION_WELCOME;
if (!token)
  throw new Error("Set TROVE_SESSION_WELCOME to the sign-in token of a member with no interview yet.");
// Playwright's own headless Chromium unless CHROME_PATH names a browser (the installed Chrome app takes focus on macOS).
const CHROME = process.env.CHROME_PATH;
const engines = (process.env.ENGINES ?? "chromium,webkit").split(",");
const SIZES = [
  [1440, 900],
  [1280, 720],
  [390, 844],
];

let failed = 0;
function check(ok, what) {
  if (!ok) failed++;
  console.log(`${ok ? "ok  " : "FAIL"} ${what}`);
}

function measure() {
  const card = document.querySelector(".wl-card").getBoundingClientRect();
  const start = [...document.querySelectorAll(".wl-foot button")].at(-1).getBoundingClientRect();
  const fields = [...document.querySelectorAll(".wl-card .cwru-field input")].map((e) =>
    e.getBoundingClientRect(),
  );
  return {
    card: [card.top, card.height].map(Math.round),
    start: [start.top, start.bottom].map(Math.round),
    fields: fields.map((r) => [r.left, r.top, r.right, r.bottom].map(Math.round)),
    inside: fields.every((r) => r.left >= card.left && r.right <= card.right),
    viewH: innerHeight,
    sideways: document.documentElement.scrollWidth > innerWidth,
  };
}

for (const engine of engines) {
  const browser =
    engine === "webkit" ? await webkit.launch() : await chromium.launch({ executablePath: CHROME });
  for (const [width, height] of SIZES) {
    const at = `${engine} ${width}×${height}`;
    const context = await browser.newContext({ viewport: { width, height }, reducedMotion: "reduce" });
    await context.addCookies([{ name: "trove_session", value: token, url: origin }]);
    const page = await context.newPage();
    await page.goto(`${origin}/interview`);
    await page.waitForSelector(".wl-card .cwru-fields", { timeout: 60000 });
    await page.evaluate(() =>
      Promise.all(document.getAnimations().map((a) => a.finished.catch(() => undefined))),
    );

    const empty = await page.evaluate(measure);
    check(empty.fields.length === 3, `${at}: City, Program and Class year are there`);
    check(
      empty.start[1] <= empty.viewH,
      `${at}: Start is in the window, empty (bottom ${empty.start[1]} of ${empty.viewH})`,
    );
    check(!empty.sideways && empty.inside, `${at}: nothing overflows, empty`);

    await page.getByLabel("City").fill("Cleveland Heights, OH");
    await page.getByLabel("Program").fill("PhD Macromolecular Science and Engineering");
    await page.getByLabel("Class year").fill("2019x7");
    await page.getByLabel("Program").focus();
    const filled = await page.evaluate(measure);
    check(
      (await page.getByLabel("Class year").inputValue()) === "2019",
      `${at}: Class year keeps four digits`,
    );
    check(filled.start[1] <= filled.viewH, `${at}: Start is in the window, filled`);
    check(!filled.sideways && filled.inside, `${at}: nothing overflows, filled`);
    check(
      JSON.stringify([empty.card, empty.start, empty.fields]) ===
        JSON.stringify([filled.card, filled.start, filled.fields]),
      `${at}: nothing moves while typing`,
    );
    await context.close();
  }
  await browser.close();
}

console.log(failed ? `${failed} failed` : "all passed");
process.exit(failed ? 1 : 0);
