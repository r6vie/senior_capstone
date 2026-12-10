// Dictating into the answer, with the Librarian's notes (Josef, 2026-12-08), in Chrome and WebKit at 1440 and 390.
// A scripted recognizer says a long answer a word at a time (interim results, revisions, finals), the look's reply is
// stubbed with three notes, and every frame records where each line of the answer sits. Meanwhile the member fixes a
// word in the first sentence, goes quiet for 11 seconds (the recognizer ends itself, as Chrome does), and the tab is
// hidden and shown again. It asserts:
//   - no line ever rises once it has gone down (a note's opened line never closes and opens again);
//   - dictation is still on after the silence and after the tab was away, and the page never reloaded;
//   - the fix stays, and every word said is in the answer, in order, after it.
//
//   TROVE_ORIGIN=http://localhost:5173 TROVE_SESSION_INTERVIEW=<token of a member at a question> \
//     npm --prefix web run test:dictation
//
// Exits 1 when any check fails.

import { chromium, webkit } from "playwright-core";

const origin = process.env.TROVE_ORIGIN ?? "http://localhost:5173";
const token = process.env.TROVE_SESSION_INTERVIEW;
if (!token)
  throw new Error("Set TROVE_SESSION_INTERVIEW to the sign-in token of a member at an interview question.");
// Playwright's own headless Chromium unless CHROME_PATH names a browser: the installed Chrome app shows on the
// screen and takes focus on macOS, even headless.
const CHROME = process.env.CHROME_PATH;
const engines = (process.env.ENGINES ?? "chromium,webkit").split(",");
const widths = (process.env.WIDTHS ?? "1440,390").split(",").map(Number);

const SAID =
  "I run the stockroom at a hardware store. We count every shelf each Friday before the trucks come in and it takes two hours. Nobody labels the bins so they get mixed up all the time. Kanban helped a lot more than I thought it would. Now the new hires can find things on their first day.";
const MARKS = [
  { id: "m_u", move: "underline", anchor: "stockroom", occurrence: 1, note: "which one?" },
  { id: "m_q", move: "question", anchor: "two hours", occurrence: 1, note: "every week?" },
  { id: "m_c", move: "circle", anchor: "Kanban", occurrence: 1, note: "how?" },
];

// The browser's recognizer, scripted: a word every 180ms, the last interim word sometimes misheard, a final result
// every few words, and after 8 seconds of silence a no-speech error and an end, as Chrome does.
function scriptedRecognizer(said) {
  const words = said.split(" ");
  window.__heard = 0;
  window.__starts = 0;
  class Recognition {
    start() {
      window.__starts++;
      let pending = [];
      let quiet = 0;
      this.timer = setInterval(() => {
        if (window.__silent || window.__heard >= words.length) {
          quiet += 180;
          if (quiet >= 8000) {
            clearInterval(this.timer);
            this.settle(pending);
            pending = [];
            this.onerror?.({ error: "no-speech" });
            this.onend?.();
          }
          return;
        }
        quiet = 0;
        pending.push(words[window.__heard++]);
        const misheard = pending.map((w, i) =>
          i === pending.length - 1 && Math.random() < 0.3 ? `${w}s` : w,
        );
        const isFinal = pending.length >= 9 || (/[.]$/.test(pending.at(-1)) && Math.random() < 0.5);
        const transcript = (isFinal ? pending : misheard).join(" ");
        this.onresult?.({ resultIndex: 0, results: [{ isFinal, 0: { transcript } }] });
        if (isFinal) pending = [];
      }, 180);
      this.pending = () => pending;
    }
    // Like Chrome, the words still in flight are settled before recognition ends.
    settle(pending) {
      if (pending.length)
        this.onresult?.({
          resultIndex: 0,
          results: [{ isFinal: true, 0: { transcript: pending.join(" ") } }],
        });
    }
    stop() {
      clearInterval(this.timer);
      this.settle(this.pending?.() ?? []);
      setTimeout(() => this.onend?.(), 50);
    }
    abort() {
      clearInterval(this.timer);
    }
  }
  window.SpeechRecognition = Recognition;
}

// Each frame: the foot of every line of the answer, from the field's top.
function record() {
  window.__frames = [];
  const field = document.querySelector(".lib-field");
  const tick = () => {
    const box = field.getBoundingClientRect();
    const range = document.createRange();
    range.selectNodeContents(field);
    const feet = [];
    for (const line of range.getClientRects()) {
      if (!line.width) continue;
      const foot = Math.round((line.bottom - box.top) * 10) / 10;
      if (!feet.some((y) => Math.abs(y - foot) < 4)) feet.push(foot);
    }
    window.__frames.push(feet.sort((a, b) => a - b));
    if (!window.__stop) requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}

function selectWord(element, word) {
  const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    const at = node.nodeValue.indexOf(word);
    if (at < 0) continue;
    const range = document.createRange();
    range.setStart(node, at);
    range.setEnd(node, at + word.length);
    getSelection().removeAllRanges();
    getSelection().addRange(range);
    element.focus();
    return;
  }
}

function setVisibility(state) {
  Object.defineProperty(document, "visibilityState", { configurable: true, get: () => state });
  document.dispatchEvent(new Event("visibilitychange"));
}

const wordsOf = (text) =>
  text
    .toLowerCase()
    .replace(/[^a-z ]/g, "")
    .split(/\s+/)
    .filter(Boolean);

const failures = [];
for (const engine of engines) {
  const browser =
    engine === "webkit" ? await webkit.launch() : await chromium.launch({ executablePath: CHROME });
  for (const width of widths) {
    const tag = `${engine} ${width}`;
    const check = (name, ok) => {
      if (!ok) failures.push(`${tag}: ${name}`);
    };
    const context = await browser.newContext({ viewport: { width, height: width > 500 ? 900 : 844 } });
    await context.addCookies([
      { name: "trove_session", value: token, domain: new URL(origin).hostname, path: "/" },
    ]);
    await context.addInitScript(scriptedRecognizer, SAID);
    const page = await context.newPage();
    await page.route("**/api/interview/notes", (route) => {
      const text = JSON.parse(route.request().postData() ?? "{}").text ?? "";
      const add = MARKS.filter((mark) => text.includes(mark.anchor));
      return route.fulfill({ json: { silent: false, marks: { keep: [], add, erase: [] } } });
    });
    await page.goto(`${origin}/interview`);
    const resume = page.getByRole("button", { name: /Back to the question/i });
    const field = page.getByRole("textbox", { name: "Your answer" });
    await Promise.race([field.waitFor({ timeout: 20000 }), resume.waitFor({ timeout: 20000 })]);
    if (await resume.isVisible()) await resume.click();
    await field.click();
    await page.keyboard.press("Meta+A");
    await page.keyboard.press("Backspace");
    const speak = page.getByRole("button", { name: "Speak" });
    const speakAt = await speak.boundingBox();
    await speak.click();
    await page.evaluate(record);
    // Josef, 2026-12-09: Speak itself becomes Stop, in its place and at its size; there is no Cancel.
    const stopAt = await page.getByRole("button", { name: "Stop" }).boundingBox();
    check(
      `Stop isn't where Speak was (${JSON.stringify(speakAt)} → ${JSON.stringify(stopAt)})`,
      ["x", "y", "width", "height"].every((key) => Math.abs(speakAt[key] - stopAt[key]) < 0.5),
    );
    check("a Cancel button is shown", (await page.getByRole("button", { name: "Cancel" }).count()) === 0);

    // Mid-dictation, fix a word in the first sentence while the words keep coming.
    await page.waitForFunction(() => window.__heard >= 14, null, { timeout: 30000 });
    await field.evaluate(selectWord, "hardware");
    await page.keyboard.type("paint", { delay: 60 });

    // A long silence: the recognizer ends itself, and dictation must carry on.
    await page.waitForFunction(() => window.__heard >= 30, null, { timeout: 30000 });
    await page.evaluate(() => {
      window.__silent = true;
    });
    await page.waitForTimeout(11000);
    const silence = await page.evaluate(() => ({
      on: Boolean(document.querySelector(".iv-listening")),
      starts: window.__starts,
    }));
    check("dictation ended in the silence", silence.on && silence.starts > 1);

    // Away and back.
    await page.evaluate(setVisibility, "hidden");
    await page.waitForTimeout(1500);
    check(
      "dictation ended when the tab was hidden",
      await page.evaluate(() => Boolean(document.querySelector(".iv-listening"))),
    );
    await page.evaluate(setVisibility, "visible");
    await page.evaluate(() => {
      window.__silent = false;
    });
    await page.waitForFunction((n) => window.__heard >= n, SAID.split(" ").length, { timeout: 60000 });
    await page.waitForTimeout(6000);
    check(
      "the page reloaded",
      (await page.evaluate(() => performance.getEntriesByType("navigation").length)) === 1,
    );

    const frames = await page.evaluate(() => {
      window.__stop = true;
      return window.__frames;
    });
    const marks = await page.evaluate(() => document.querySelectorAll(".lib-mark").length);
    check(`${marks} of 3 notes drawn`, marks === 3);
    // A line's foot only goes down, as lines above it open; a rise after it has gone down is a bob.
    const lowest = new Map();
    const rises = [];
    for (const [index, feet] of frames.entries())
      for (const [line, foot] of feet.entries()) {
        const low = lowest.get(line);
        if (low !== undefined && foot < low - 1)
          rises.push(`line ${line + 1}: ${low}→${foot} (frame ${index})`);
        lowest.set(line, Math.max(low ?? foot, foot));
      }
    check(`lines rose ${rises.length} times (${rises.slice(0, 3).join("; ")})`, rises.length === 0);

    await page.getByRole("button", { name: "Stop" }).click();
    await page.waitForTimeout(800);
    const final = await field.evaluate((element) => element.textContent);
    const got = wordsOf(final);
    const want = wordsOf(SAID.replace("hardware", "paint"));
    const wrong = Math.abs(got.length - want.length) + got.filter((word, i) => word !== want[i]).length;
    check("the fix made mid-dictation was lost", final.includes("a paint store"));
    check(`${wrong} words missing or out of place: ${final}`, wrong === 0);
    console.log(
      `${tag}: ${frames.length} frames, ${rises.length} rises, restarts ${silence.starts - 1}, notes ${marks}, words wrong ${wrong}`,
    );
    await context.close();
  }
  await browser.close();
}

if (failures.length) {
  console.log(`\n${failures.length} failing:\n  ${failures.join("\n  ")}`);
  process.exit(1);
}
console.log("\nall passing");
