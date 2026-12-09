// Is every word in the search field whole? In a production build (vite preview), in Chrome and WebKit, the header's
// field is checked closed (its placeholder), open with each example the prompt rotates through, and with typed words,
// at 1440x900 and 1000x560 (signed in and as a visitor) and on a 390x664 phone (Josef 2026-12-08: "the g is clipped
// but sometimes the end quote is clipped", and the caret hit the A of "Ask").
// The ink is measured, not the boxes: an italic glyph reaches past its advance (the A to the left, a quote or an f to
// the right, g and p below), so each line's ink is its laid-out glyphs plus the font's own overhangs. It must sit
// inside every box that clips it (any ancestor that isn't overflow: visible, the input's own box for its text) and
// inside the bar, ROOM px clear of each edge. With the field empty the caret stands at the input's start: the
// example's ink starts at least CARET px after it. And the example is centred optically: its capitals' middle and its
// x-height's middle sit evenly about the bar's middle, within 1px.
//
//   TROVE_API_PORT=8000 TROVE_SESSION=<token> npm --prefix web run test:search-field
//
// Exits 1 when any check fails.

import { mkdtempSync } from "node:fs";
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
const PORT = Number(process.env.TROVE_PREVIEW_PORT ?? 4323);
const ROOM = 1;
const CARET = 2;
const PLACES = [
  { width: 1440, height: 900, member: true },
  { width: 1000, height: 560, member: true },
  { width: 1440, height: 900, member: false },
  { width: 390, height: 664, member: true },
];
const only = process.argv.slice(2);

const outDir = mkdtempSync(path.join(tmpdir(), "trove-search-field-"));
await build({ root, logLevel: "warn", build: { outDir, emptyOutDir: true } });
const server = await preview({
  root,
  logLevel: "warn",
  build: { outDir },
  preview: { port: PORT, strictPort: true },
});
const origin = `http://localhost:${PORT}`;

/** The ink of a line of text, and the boxes that may clip it. `what`: "prompt", "placeholder" or "typed". */
async function measure(page, what) {
  return page.evaluate(async (what) => {
    await document.fonts.ready;
    const context = document.createElement("canvas").getContext("2d");
    const bar = document.querySelector("label.search");
    const input = bar.querySelector("input");
    const barBox = bar.getBoundingClientRect();
    const border = Number.parseFloat(getComputedStyle(bar).borderTopWidth) || 0;
    const inner = {
      left: barBox.left + border,
      top: barBox.top + border,
      right: barBox.right - border,
      bottom: barBox.bottom - border,
    };
    const middle = (inner.top + inner.bottom) / 2;
    const clips = [{ name: "the bar", ...inner }];
    const clipsAbove = (element) => {
      for (let at = element; at && at !== document.body; at = at.parentElement) {
        const style = getComputedStyle(at);
        if (style.overflowX === "visible" && style.overflowY === "visible") continue;
        const box = at.getBoundingClientRect();
        clips.push({
          name: at.className || at.tagName,
          left: box.left,
          top: box.top,
          right: box.right,
          bottom: box.bottom,
        });
      }
    };
    let text;
    let ink;
    let caps;
    let xHeight;
    if (what === "prompt") {
      const prompt = document.querySelector(".sh-prompt");
      if (!prompt || prompt.hasAttribute("data-empty")) return null;
      clipsAbove(prompt);
      context.font = getComputedStyle(prompt).font;
      // The glyphs as laid out: the line's first and last characters, and its content area for the baseline.
      const nodes = [];
      const walk = document.createTreeWalker(prompt, NodeFilter.SHOW_TEXT);
      while (walk.nextNode()) {
        const node = walk.currentNode;
        if (node.parentElement?.closest("[data-leaving]") || !node.textContent.trim()) continue;
        nodes.push(node);
      }
      text = nodes.map((node) => node.textContent).join("");
      const charBox = (node, index) => {
        const range = document.createRange();
        range.setStart(node, index);
        range.setEnd(node, index + 1);
        return range.getBoundingClientRect();
      };
      const first = nodes[0];
      const last = nodes[nodes.length - 1];
      const start = charBox(first, first.textContent.search(/\S/));
      const lastIndex = last.textContent.search(/\S\s*$/);
      const end = charBox(last, lastIndex);
      const metrics = context.measureText(text);
      const font = context.measureText("Hg");
      const scale = start.height / (font.fontBoundingBoxAscent + font.fontBoundingBoxDescent);
      const baseline = start.top + font.fontBoundingBoxAscent * scale;
      ink = {
        left: start.left - context.measureText(text[0]).actualBoundingBoxLeft,
        right: end.left + context.measureText(last.textContent[lastIndex]).actualBoundingBoxRight,
        top: baseline - metrics.actualBoundingBoxAscent,
        bottom: baseline + metrics.actualBoundingBoxDescent,
      };
      caps = baseline - context.measureText("H").actualBoundingBoxAscent / 2;
      xHeight = baseline - context.measureText("x").actualBoundingBoxAscent / 2;
    } else {
      // The input's own text: it draws inside its own box, vertically centred on its content area.
      const style = getComputedStyle(input);
      // A phone's closed field is a 44px button: its input is there to be tapped, not seen.
      if (Number(style.opacity) < 0.05) return null;
      context.font = style.font;
      text = what === "placeholder" ? input.placeholder : input.value;
      if (!text) return null;
      const box = input.getBoundingClientRect();
      clips.push({ name: "the input", left: box.left, top: box.top, right: box.right, bottom: box.bottom });
      clipsAbove(input.parentElement);
      const metrics = context.measureText(text);
      const font = context.measureText("Hg");
      const content = font.fontBoundingBoxAscent + font.fontBoundingBoxDescent;
      const left = box.left + (Number.parseFloat(style.paddingLeft) || 0);
      const baseline = (box.top + box.bottom) / 2 - content / 2 + font.fontBoundingBoxAscent;
      ink = {
        left: left - metrics.actualBoundingBoxLeft,
        right: left + metrics.actualBoundingBoxRight,
        top: baseline - metrics.actualBoundingBoxAscent,
        bottom: baseline + metrics.actualBoundingBoxDescent,
      };
    }
    const caret =
      input.getBoundingClientRect().left + (Number.parseFloat(getComputedStyle(input).paddingLeft) || 0);
    return { text, ink, clips, caret, middle, caps, xHeight };
  }, what);
}

function judge(seen, what) {
  const problems = [];
  const { ink } = seen;
  for (const clip of seen.clips) {
    const short = {
      left: ink.left - clip.left,
      top: ink.top - clip.top,
      right: clip.right - ink.right,
      bottom: clip.bottom - ink.bottom,
    };
    for (const [side, room] of Object.entries(short))
      if (room < ROOM) problems.push(`"${seen.text}": ${room.toFixed(1)}px from ${clip.name}'s ${side}`);
  }
  if (what === "prompt") {
    const gap = ink.left - seen.caret;
    if (gap < CARET) problems.push(`"${seen.text}": its first letter ${gap.toFixed(1)}px from the caret`);
    const off = (seen.caps + seen.xHeight) / 2 - seen.middle;
    if (Math.abs(off) > 1) problems.push(`"${seen.text}": ${off.toFixed(1)}px off the bar's middle`);
  }
  return problems;
}

let failed = 0;
const engines = {
  chromium: () => chromium.launch({ executablePath: CHROME, headless: true }),
  webkit: () => webkit.launch({ headless: true }),
};
for (const [engineName, launch] of Object.entries(engines)) {
  if (only.length && !only.includes(engineName)) continue;
  const browser = await launch();
  for (const place of PLACES) {
    if (place.member && !process.env.TROVE_SESSION) continue;
    const context = await browser.newContext({
      viewport: { width: place.width, height: place.height },
      hasTouch: place.width < 720,
    });
    if (place.member)
      await context.addCookies([
        { name: "trove_session", value: process.env.TROVE_SESSION, domain: "localhost", path: "/" },
      ]);
    const page = await context.newPage();
    // The prompt changes its example every 5s: the clock is moved on rather than waited for.
    await page.clock.install();
    await page.goto(origin);
    await page.clock.runFor(1500);
    const problems = [];
    const closed = await measure(page, "placeholder");
    if (closed) problems.push(...judge(closed, "placeholder"));
    const field = page.locator("label.search input").first();
    await field.click();
    await page.clock.runFor(1500);
    const seen = new Set();
    // Through two rounds of the examples, and halfway through each swap as well as after it.
    for (let turn = 0; turn < 16; turn++) {
      for (const wait of [120, 4880]) {
        await page.clock.runFor(wait);
        const prompt = await measure(page, "prompt");
        if (!prompt) continue;
        seen.add(prompt.text);
        problems.push(...judge(prompt, "prompt"));
      }
    }
    await field.pressSequentially("grant writing, plotting", { delay: 20 });
    const typed = await measure(page, "typed");
    if (typed) problems.push(...judge(typed, "typed"));
    const unique = [...new Set(problems)];
    console.log(
      `${engineName} ${place.width}x${place.height} ${place.member ? "member" : "visitor"}: ${seen.size} examples; ${
        unique.length ? unique.join("; ") : "ok"
      }`,
    );
    failed += unique.length;
    await context.close();
  }
  await browser.close();
}
await server.close();
if (!process.env.TROVE_SESSION) console.log("No TROVE_SESSION: only the visitor's field was checked.");
console.log(failed ? `${failed} problems` : "Every word in the search field is whole.");
process.exit(failed ? 1 : 0);
