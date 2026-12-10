// Is any text cut by the box it sits in? Every page, in Chrome and WebKit at the resize walk's windows, element by
// element: each field (input, textarea, select, the answer box), with its placeholder and with a probe that reaches
// every edge a line can ("Mensah Č “gyj”": an accent above the caps, descenders, quotes), and every box that clips
// (overflow, an ellipsis, a clamp): buttons, labels, chips, tabs, titles, the names on covers and spines, each as it
// is and again with "Čgj " put in front of its words (an accent over a capital, descenders).
//
// It draws only that element's text, in magenta on white, and finds the ink in a screenshot. It fails when:
//   - a field's ink is shorter or narrower than the font says that line is (the field cut it), or comes within 1px of
//     the field's own edge;
//   - a placeholder's ink starts left of where the caret stands (an italic leaning into the caret);
//   - a clipping box, drawn again with its overflow showing, gains ink just past an edge: an overhang, a descender or
//     an accent the clip took (more than half a line past the edge is the rest of the text, an ellipsis or a clamp's
//     by design, and passes).
// A list that is scrolling isn't judged (what's past its edge is scrolled away, not cut), and a field too narrow for
// the probe gets a short one with the same reach.
// Search (web/src/features/discovery/search) has its own checks and is left out.
//
//   TROVE_ORIGIN=http://localhost:5173 TROVE_SESSION=<token> npm --prefix web run test:text-ink
//
// The same tokens as web/e2e/resize.mjs, each optional (a page whose token isn't given is skipped):
// TROVE_SESSION, TROVE_SESSION_NEW, TROVE_SESSION_INTERVIEW, TROVE_SESSION_CHOOSING, TROVE_SESSION_REVIEWING and
// TROVE_CHECKOUT. ENGINES=chromium (or webkit) runs one; SIZES=1440x900,390x664 picks windows; PAGES=shelf-in,my-book
// picks pages. Exits 1 on any cut.

import { chromium, webkit } from "playwright-core";

const origin = process.env.TROVE_ORIGIN ?? "http://localhost:5173";
// Playwright's own headless Chromium unless CHROME_PATH names a browser: the installed Chrome app shows on the
// screen and takes focus on macOS, even headless.
const CHROME = process.env.CHROME_PATH;
const engines = (process.env.ENGINES ?? "chromium,webkit").split(",");
const sizes = (process.env.SIZES ?? "1440x900,1280x720,1024x640,900x600,800x500,390x664,375x560,844x390")
  .split(",")
  .map((size) => size.split("x").map(Number));
const tokens = {
  member: process.env.TROVE_SESSION,
  new: process.env.TROVE_SESSION_NEW,
  interview: process.env.TROVE_SESSION_INTERVIEW,
  choosing: process.env.TROVE_SESSION_CHOOSING,
  reviewing: process.env.TROVE_SESSION_REVIEWING,
};
const checkout = process.env.TROVE_CHECKOUT;
const PROBE = "Mensah Č “gyj”";
const SHORT_PROBE = "Čgj";

const ONLY = process.env.PAGES?.split(",");
const ALL_PAGES = [
  ["sign-in", null, "/sign-in"],
  ["sign-up", null, "/sign-up"],
  ["reset", null, "/reset-password"],
  ["verify", null, "/verify"],
  ["terms", null, "/terms"],
  ["privacy", null, "/privacy"],
  ["lost", null, "/nowhere-at-all"],
  ["shelf-out", null, "/"],
  ["shelf-in", "member", "/"],
  ["my-book", "member", "/my-book"],
  ["settings", "member", "/my-book#settings"],
  ["checkouts", "member", "/checkouts"],
  ["room", "member", checkout ? `/checkouts/${checkout}` : null],
  ["past-meets", "member", "/past-meets"],
  ["no-book", "new", "/my-book"],
  ["welcome", "new", "/interview"],
  ["question", "interview", "/interview"],
  ["title-pick", "choosing", "/interview"],
  ["review", "reviewing", "/interview"],
];
const PAGES = ONLY ? ALL_PAGES.filter(([name]) => ONLY.includes(name)) : ALL_PAGES;

// In the page: every field, and every box that clips text, on the page (each is scrolled into view to be measured).
function candidates() {
  const out = [];
  const shown = (element) => {
    const box = element.getBoundingClientRect();
    const style = getComputedStyle(element);
    return box.width > 4 && box.height > 4 && style.visibility !== "hidden" && Number(style.opacity) > 0.05;
  };
  const label = (element) => {
    const own = [element.tagName.toLowerCase(), ...[...element.classList].slice(0, 3)].join(".");
    const parent = element.parentElement ? [...element.parentElement.classList].slice(0, 2).join(".") : "";
    return parent ? `.${parent} > ${own}` : own;
  };
  for (const element of document.querySelectorAll("body *")) {
    if (!shown(element)) continue;
    if (element.closest('[role="search"], [class*="search"], [class*="Search"]')) continue;
    const style = getComputedStyle(element);
    const field = element.matches(
      "input:not([type=checkbox], [type=radio], [type=range], [type=hidden], [type=file], [type=submit]), textarea, select, [contenteditable]:not([contenteditable=false])",
    );
    const clamp = style.webkitLineClamp && style.webkitLineClamp !== "none";
    const truncates = style.textOverflow === "ellipsis" || Boolean(clamp);
    const clips = /hidden|clip|auto|scroll/.test(style.overflowX + style.overflowY) || truncates;
    if (!field && (!clips || !element.textContent.trim())) continue;
    if (!field && element.querySelector("input, textarea, select, [contenteditable]")) continue;
    // A scrolling list or a page isn't a text box: its edges cut whole items, which is what it's for.
    if (!field && element.getBoundingClientRect().height > 400) continue;
    // Nor is a shorter one that is scrolling: showing its overflow loses the scroll, and the two pictures no longer
    // hold the same words (the checkout room's messages and week).
    if (!field && /auto|scroll/.test(style.overflowY) && element.scrollHeight > element.clientHeight + 1)
      continue;
    const id = `ink${out.length}`;
    element.dataset.inkId = id;
    out.push({
      id,
      label: label(element),
      field,
      password: element.type === "password",
      select: element.tagName === "SELECT",
      placeholder: element.getAttribute("placeholder") || element.dataset.placeholder || null,
      truncates,
    });
  }
  return out;
}

// In the page: draw only this element's text, in magenta, and say where its boxes are and what its line should be.
function isolate({ id, mode }) {
  const element = document.querySelector(`[data-ink-id="${id}"]`);
  for (const other of document.querySelectorAll("[data-ink-probe]")) other.removeAttribute("data-ink-probe");
  element.dataset.inkProbe = mode;
  if (!document.getElementById("ink-style")) {
    const style = document.createElement("style");
    style.id = "ink-style";
    style.textContent = `
      [data-ink-probe], [data-ink-probe] * { color: #f0f !important; -webkit-text-fill-color: #f0f !important;
        caret-color: transparent !important; text-shadow: none !important; text-decoration-color: transparent !important;
        transition: none !important; animation: none !important; }
      [data-ink-probe] { background: #fff !important; border-color: transparent !important; box-shadow: none !important;
        outline: none !important; }
      [data-ink-probe] *, [data-ink-probe] *::before, [data-ink-probe] *::after, [data-ink-probe]::before,
      [data-ink-probe]::after { background: transparent !important; border-color: transparent !important;
        box-shadow: none !important; }
      [data-ink-probe]::placeholder { color: #f0f !important; -webkit-text-fill-color: #f0f !important; opacity: 1 !important; }
      [data-ink-probe] img, [data-ink-probe] svg, [data-ink-probe] canvas, [data-ink-probe] video { visibility: hidden !important; }`;
    document.head.append(style);
  }
  const box = element.getBoundingClientRect();
  const style = getComputedStyle(element);
  const px = (value) => Number.parseFloat(value) || 0;
  const pad = {
    l: box.left + px(style.borderLeftWidth),
    t: box.top + px(style.borderTopWidth),
    r: box.right - px(style.borderRightWidth),
    b: box.bottom - px(style.borderBottomWidth),
  };
  const content = { l: pad.l + px(style.paddingLeft), r: pad.r - px(style.paddingRight) };
  const placeholder = mode === "placeholder";
  const text = placeholder
    ? element.getAttribute("placeholder") || element.dataset.placeholder || ""
    : "value" in element && element.tagName !== "SELECT"
      ? element.value
      : element.textContent.trim();
  const canvas = document.createElement("canvas").getContext("2d");
  canvas.font = placeholder ? getComputedStyle(element, "::placeholder").font || style.font : style.font;
  const metrics = canvas.measureText(text);
  const line =
    element.tagName === "TEXTAREA" || element.isContentEditable || text.includes("\n")
      ? null
      : {
          h: metrics.actualBoundingBoxAscent + metrics.actualBoundingBoxDescent,
          w: metrics.actualBoundingBoxLeft + metrics.actualBoundingBoxRight,
        };
  return { pad, content, line, lineHeight: px(style.lineHeight) || px(style.fontSize) * 1.2 };
}

// In the page: the magenta ink's box in a screenshot of `clip`.
async function inkIn({ data, clip }) {
  const image = new Image();
  image.src = `data:image/png;base64,${data}`;
  await image.decode();
  const canvas = document.createElement("canvas");
  canvas.width = image.width;
  canvas.height = image.height;
  const context = canvas.getContext("2d");
  context.drawImage(image, 0, 0);
  const pixels = context.getImageData(0, 0, canvas.width, canvas.height).data;
  const scale = image.width / clip.width;
  let left = Number.POSITIVE_INFINITY;
  let top = Number.POSITIVE_INFINITY;
  let right = Number.NEGATIVE_INFINITY;
  let bottom = Number.NEGATIVE_INFINITY;
  for (let y = 0; y < canvas.height; y++)
    for (let x = 0; x < canvas.width; x++) {
      const i = (y * canvas.width + x) * 4;
      const [r, g, b] = [pixels[i], pixels[i + 1], pixels[i + 2]];
      if (r - g > 40 && b - g > 40) {
        left = Math.min(left, x);
        right = Math.max(right, x);
        top = Math.min(top, y);
        bottom = Math.max(bottom, y);
      }
    }
  if (left === Number.POSITIVE_INFINITY) return null;
  return {
    l: clip.x + left / scale,
    t: clip.y + top / scale,
    r: clip.x + (right + 1) / scale,
    b: clip.y + (bottom + 1) / scale,
  };
}

// In the page: put "Čgj " in front of a box's first words, or take it out again.
function stress({ id, on }) {
  const element = document.querySelector(`[data-ink-id="${id}"]`);
  const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    if (on && node.nodeValue.trim()) {
      element.dataset.inkText = node.nodeValue;
      node.nodeValue = `Čgj ${node.nodeValue.trimStart()}`;
      return;
    }
    if (!on && node.nodeValue.startsWith("Čgj ")) {
      node.nodeValue = element.dataset.inkText;
      return;
    }
  }
}

async function measure(page, id, mode, wide) {
  // In view, so the window's own edge never cuts what's measured.
  await page.evaluate((id) => {
    document.querySelector(`[data-ink-id="${id}"]`).scrollIntoView({ block: "center", inline: "nearest" });
  }, id);
  const box = await page.evaluate(isolate, { id, mode });
  const margin = wide ? Math.max(12, Math.ceil(box.lineHeight * 1.6)) : 6;
  const viewport = page.viewportSize();
  const x = Math.max(0, box.pad.l - margin);
  const y = Math.max(0, box.pad.t - margin);
  const clip = {
    x,
    y,
    width: Math.min(viewport.width, box.pad.r + margin) - x,
    height: Math.min(viewport.height, box.pad.b + margin) - y,
  };
  if (clip.width < 2 || clip.height < 2) return { ...box, ink: null };
  const shot = await page.screenshot({ clip, animations: "disabled", caret: "hide" });
  return { ...box, ink: await page.evaluate(inkIn, { data: shot.toString("base64"), clip }) };
}

const cuts = [];
for (const engine of engines) {
  const browser = await (engine === "webkit" ? webkit.launch() : chromium.launch({ executablePath: CHROME }));
  for (const [name, who, path] of PAGES) {
    if (!path || (who && !tokens[who])) continue;
    for (const [width, height] of sizes) {
      const tag = `${engine} ${name} ${width}×${height}`;
      const context = await browser.newContext({ viewport: { width, height } });
      if (who)
        await context.addCookies([
          { name: "trove_session", value: tokens[who], domain: new URL(origin).hostname, path: "/" },
        ]);
      const page = await context.newPage();
      await page.emulateMedia({ reducedMotion: "reduce" });
      await page.goto(origin + path);
      await page.waitForLoadState("networkidle").catch(() => {});
      await page.evaluate(() => document.fonts.ready);
      await page.waitForTimeout(1200);
      const found = await page.evaluate(candidates);
      let cut = 0;
      for (const item of found) {
        const modes = item.field
          ? [...(item.placeholder ? ["placeholder"] : []), ...(item.password || item.select ? [] : ["probe"])]
          : ["text", "stress"];
        for (const mode of modes) {
          if (item.field)
            await page.evaluate(
              ({ id, value, short }) => {
                const element = document.querySelector(`[data-ink-id="${id}"]`);
                if (element.isContentEditable) element.textContent = value;
                else element.value = value;
                // A probe longer than the field (Class year, 100px on a phone) scrolls its own descenders out of sight.
                if (value && element.tagName === "INPUT" && element.scrollWidth > element.clientWidth + 1)
                  element.value = short;
              },
              { id: item.id, value: mode === "probe" ? PROBE : "", short: SHORT_PROBE },
            );
          // The box's own words with an accent over a capital and descenders put in front, as a name like Čapek or a
          // title with a "g" would draw.
          if (mode === "stress") await page.evaluate(stress, { id: item.id, on: true });
          const drawn = await measure(page, item.id, mode, false);
          if (!drawn.ink) continue;
          const problems = [];
          if (item.field) {
            const room = {
              left: drawn.ink.l - drawn.pad.l,
              top: drawn.ink.t - drawn.pad.t,
              right: drawn.pad.r - drawn.ink.r,
              bottom: drawn.pad.b - drawn.ink.b,
            };
            for (const [side, value] of Object.entries(room))
              if (value < 1) problems.push(`${value.toFixed(1)}px of room at the ${side}`);
            const inkHeight = drawn.ink.b - drawn.ink.t;
            // A field clips its text to its line: a line drawn shorter than the font draws it has lost its top or foot.
            if (drawn.line && inkHeight < drawn.line.h - 1.5)
              problems.push(`${inkHeight.toFixed(1)}px of a ${drawn.line.h.toFixed(1)}px line drawn`);
            if (mode === "placeholder" && drawn.ink.l - drawn.content.l < -0.25)
              problems.push(`ink ${(drawn.content.l - drawn.ink.l).toFixed(1)}px left of the caret`);
          } else {
            // Drawn again with its overflow showing: what the clip took.
            await page.evaluate((id) => {
              const element = document.querySelector(`[data-ink-id="${id}"]`);
              element.dataset.inkWas = element.style.cssText;
              element.style.setProperty("overflow", "visible", "important");
              element.style.setProperty("text-overflow", "clip", "important");
            }, item.id);
            const open = await measure(page, item.id, mode, true);
            await page.evaluate((id) => {
              const element = document.querySelector(`[data-ink-id="${id}"]`);
              element.style.cssText = element.dataset.inkWas;
            }, item.id);
            if (open.ink) {
              const more = {
                left: drawn.ink.l - open.ink.l,
                top: drawn.ink.t - open.ink.t,
                right: item.truncates ? 0 : open.ink.r - drawn.ink.r,
                bottom: open.ink.b - drawn.ink.b,
              };
              for (const [side, value] of Object.entries(more))
                if (value > 0.5 && value < drawn.lineHeight * 0.6)
                  problems.push(`${value.toFixed(1)}px cut at the ${side}`);
            }
          }
          if (mode === "stress") await page.evaluate(stress, { id: item.id, on: false });
          if (problems.length) {
            cut++;
            cuts.push(`${tag}: ${item.label} [${mode}] ${problems.join(", ")}`);
          }
        }
      }
      console.log(`${tag}: ${found.length} checked${cut ? `, ${cut} cut` : ""}`);
      await context.close();
    }
  }
  await browser.close();
}

// Covers with a word wider than their measure (Josef, 2026-12-09: the title gets smaller type, just enough for the
// word to fit whole). Every book on the page is renamed by its API's answer, and each word of each title on a cover
// must lie inside the title's own box.
const LONG_TITLE = "Translating for My Parents";
const COVER_PAGES = ["shelf-out", "shelf-in", "my-book", "title-pick", "review"];
function renamed(value) {
  if (Array.isArray(value)) return value.map(renamed);
  if (!value || typeof value !== "object") return value;
  const out = Object.fromEntries(Object.entries(value).map(([key, inner]) => [key, renamed(inner)]));
  // A book (a card, the member's own, a public one) or a title offered for one.
  if (typeof out.title === "string" && ("author_name" in out || "design" in out || "why" in out))
    out.title = LONG_TITLE;
  return out;
}
function wordsOutside() {
  const out = [];
  for (const title of document.querySelectorAll(".book-title")) {
    const box = title.getBoundingClientRect();
    if (!box.width || !title.textContent.trim()) continue;
    const walker = document.createTreeWalker(title, NodeFilter.SHOW_TEXT);
    for (let node = walker.nextNode(); node; node = walker.nextNode())
      for (const match of node.textContent.matchAll(/\S+/g)) {
        const range = document.createRange();
        range.setStart(node, match.index);
        range.setEnd(node, match.index + match[0].length);
        const rects = [...range.getClientRects()];
        const over = Math.max(
          ...rects.map((rect) => rect.right - box.right),
          ...rects.map((rect) => box.left - rect.left),
        );
        // Broken across lines, or past the side of the title's box.
        if (rects.length > 1 || over > 0.5)
          out.push(
            `"${match[0]}" ${rects.length > 1 ? "broken" : `${over.toFixed(1)}px over`} at ${box.width.toFixed(0)}px`,
          );
      }
  }
  return out;
}
for (const engine of engines) {
  const browser = await (engine === "webkit" ? webkit.launch() : chromium.launch({ executablePath: CHROME }));
  for (const [name, who, path] of PAGES) {
    if (!COVER_PAGES.includes(name) || !path || (who && !tokens[who])) continue;
    for (const [width, height] of sizes) {
      const tag = `${engine} ${name} ${width}×${height}`;
      const context = await browser.newContext({ viewport: { width, height } });
      if (who)
        await context.addCookies([
          { name: "trove_session", value: tokens[who], domain: new URL(origin).hostname, path: "/" },
        ]);
      await context.route("**/api/**", async (route) => {
        // A request still on its way when the page closes has nowhere to go.
        try {
          const response = await route.fetch();
          if (!(response.headers()["content-type"] ?? "").includes("json"))
            return await route.fulfill({ response });
          return await route.fulfill({ response, json: renamed(await response.json()) });
        } catch {
          return undefined;
        }
      });
      const page = await context.newPage();
      await page.emulateMedia({ reducedMotion: "reduce" });
      await page.goto(origin + path);
      await page.waitForLoadState("networkidle").catch(() => {});
      await page.evaluate(() => document.fonts.ready);
      await page.waitForTimeout(1200);
      const covers = await page.evaluate(() => document.querySelectorAll(".book-title").length);
      const outside = await page.evaluate(wordsOutside);
      for (const word of outside) cuts.push(`${tag}: cover title ${word}`);
      console.log(
        `${tag}: ${covers} titles "${LONG_TITLE}"${outside.length ? `, ${outside.length} words outside` : ""}`,
      );
      await context.unrouteAll({ behavior: "ignoreErrors" });
      await context.close();
    }
  }
  await browser.close();
}

if (cuts.length) {
  console.log(`\n${cuts.length} cut:\n  ${cuts.join("\n  ")}`);
  process.exit(1);
}
console.log("\nnothing cut");
