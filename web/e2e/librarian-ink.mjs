// The Librarian's ink on a long answer (Josef, 2026-12-08), in Chrome and WebKit at 1440 × 900 and 390 × 664, typed and
// dictated, with and without reduced motion. The look's reply is stubbed with four notes, two of them over one line,
// and every frame records where the answer's lines, the box, its foot and the spectacles are. It asserts:
//   - one view: the page never scrolls; the box grows, easing, then the words scroll inside it, following the end;
//   - nothing hops: no line moves more than an eased step in a frame (a line opening for its note eases), no line
//     rises, the box's scroll never drops back, the spectacles never move and the foot only eases down;
//   - the ink: notes never overlap, each sits nearer its own line than the line above, and a circle's loop stays
//     clear of the lines above and below it and of every note.
// Reduced motion is the exception to easing: there lines open and the box grows at once.
//
//   TROVE_ORIGIN=http://localhost:5173 TROVE_SESSION_INTERVIEW=<token of a member at a question> \
//     npm --prefix web run test:librarian-ink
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
const sizes = (process.env.SIZES ?? "1440x900,390x664").split(",").map((size) => size.split("x").map(Number));
const ways = (process.env.WAYS ?? "typed,dictated,reduced").split(",");

const SAID = [
  "I run the stockroom at a hardware store and I have done it for three years now.",
  "We count every shelf each Friday before the trucks come in and it takes two hours.",
  "Nobody labels the bins so they get mixed up all the time and the counts never match the till.",
  "Kanban helped a lot more than I thought it would once the cards were on the wall.",
  "Now the new hires can find things on their first day without asking anyone.",
  "The owner asked me to write it down so the other store could try it in the spring.",
  "I wrote four pages and drew the shelves by hand because the printer was broken again.",
  "They tried it for a month and their counts matched for the first time anyone could remember.",
  "Then I trained their weekend crew on a Saturday morning before we opened.",
  // Long enough to overflow at 1440 × 900 under the shortest opening question, which leaves the box the most room.
  "Two of them had never worked in a shop before and one of them only started the week before that.",
  "I walked them down each aisle and had them put five things back where the cards said they went.",
  "By lunch they were quicker than me at the screws, which I did not mind as much as I thought I would.",
  "In June the district manager came by and photographed the wall without asking anyone about it.",
].join(" ");
const MARKS = [
  { id: "m_u", move: "underline", anchor: "stockroom", occurrence: 1, note: "which one?" },
  { id: "m_x", move: "underline", anchor: "hardware store", occurrence: 1, note: "since when?" },
  { id: "m_q", move: "question", anchor: "two hours", occurrence: 1, note: "every week?" },
  { id: "m_c", move: "circle", anchor: "Kanban", occurrence: 1, note: "how?" },
];
/** The fastest a line or the box may move while easing, in px a millisecond. A line opens 42px over 240ms and the box
 *  a line of 30px over 220ms, both easing out: at their fastest some 0.3, and up to 0.6 as WebKit's frames come
 *  unevenly. A line or the box that snaps is a whole line in one frame: 0.9 at the least (30px in two frames' time). */
const EASED_SPEED = 0.7;

// The browser's recognizer, scripted: a word every 110ms, a final result every few words.
function scriptedRecognizer(said) {
  const words = said.split(" ");
  window.__heard = 0;
  class Recognition {
    start() {
      let pending = [];
      this.timer = setInterval(() => {
        if (window.__heard >= words.length) return;
        pending.push(words[window.__heard++]);
        const isFinal = pending.length >= 7;
        this.onresult?.({ resultIndex: 0, results: [{ isFinal, 0: { transcript: pending.join(" ") } }] });
        if (isFinal) pending = [];
      }, 110);
      this.pending = () => pending;
    }
    stop() {
      clearInterval(this.timer);
      const pending = this.pending?.() ?? [];
      if (pending.length)
        this.onresult?.({
          resultIndex: 0,
          results: [{ isFinal: true, 0: { transcript: pending.join(" ") } }],
        });
      setTimeout(() => this.onend?.(), 50);
    }
    abort() {
      clearInterval(this.timer);
    }
  }
  window.SpeechRecognition = Recognition;
}

// Each painted frame: every line's top in the box's own (scrolling) coordinates, the box's height and scroll, the foot's and the
// spectacles' tops, and the page's scroll.
function record() {
  window.__frames = [];
  const field = document.querySelector(".lib-field");
  const box = document.querySelector(".lib-box");
  const foot = document.querySelector(".lib-afoot");
  const specs = document.querySelector(".iv-qmark");
  const tick = () => {
    const at = box.getBoundingClientRect();
    const range = document.createRange();
    range.selectNodeContents(field);
    const lines = [];
    for (const line of range.getClientRects()) {
      if (!line.width) continue;
      const top = line.bottom - at.top + box.scrollTop;
      if (!lines.some((y) => Math.abs(y - top) < 4)) lines.push(top);
    }
    window.__frames.push({
      at: performance.now(),
      lines: lines.sort((a, b) => a - b),
      height: at.height,
      scroll: box.scrollTop,
      foot: foot.getBoundingClientRect().top,
      specs: specs?.getBoundingClientRect().top ?? 0,
      page: document.scrollingElement.scrollTop,
    });
    if (!window.__stop) requestAnimationFrame(painted);
  };
  // Measured just after each frame is painted, not in the frame's own callback: measuring there would lay the page out
  // before the box has been given its height for the frame (a ResizeObserver does that), and read a state never seen.
  const painted = () => setTimeout(tick, 0);
  requestAnimationFrame(painted);
}

// The ink as it rests: each note's and loop's box, and every line of the answer, in the page's coordinates. Red ink is
// measured from the drawn letters' own boxes; lines from the words.
function ink() {
  const field = document.querySelector(".lib-field");
  const range = document.createRange();
  range.selectNodeContents(field);
  const lines = [];
  for (const line of range.getClientRects()) {
    if (!line.width) continue;
    const same = lines.find((other) => Math.abs(other.bottom - line.bottom) < 4);
    if (same) same.top = Math.min(same.top, line.top);
    else lines.push({ top: line.top, bottom: line.bottom });
  }
  lines.sort((a, b) => a.top - b.top);
  const marks = [...document.querySelectorAll(".lib-mark")].map((mark, index) => {
    const note = mark.querySelector(".lib-note .lib-hand");
    const loop = mark.querySelector(".lib-loop path");
    const box = (element) => {
      if (!element) return null;
      const r = element.getBoundingClientRect();
      return { top: r.top, bottom: r.bottom, left: r.left, right: r.right };
    };
    return { id: `${index + 1} (${mark.dataset.move})`, note: box(note), loop: box(loop) };
  });
  return { lines, marks };
}

const failures = [];
const table = [];
for (const engine of engines) {
  const browser =
    engine === "webkit" ? await webkit.launch() : await chromium.launch({ executablePath: CHROME });
  for (const [width, height] of sizes)
    for (const way of ways) {
      const tag = `${engine} ${width}×${height} ${way}`;
      const check = (name, ok) => {
        if (!ok) failures.push(`${tag}: ${name}`);
      };
      const context = await browser.newContext({
        viewport: { width, height },
        reducedMotion: way === "reduced" ? "reduce" : "no-preference",
      });
      await context.addCookies([
        { name: "trove_session", value: token, domain: new URL(origin).hostname, path: "/" },
      ]);
      if (way === "dictated") await context.addInitScript(scriptedRecognizer, SAID);
      const page = await context.newPage();
      await page.route("**/api/interview/notes", (route) => {
        const look = JSON.parse(route.request().postData() ?? "{}");
        const text = look.text ?? "";
        const shown = look.shown ?? [];
        const add = MARKS.filter((mark) => text.includes(mark.anchor) && !shown.includes(mark.id));
        return route.fulfill({ json: { silent: false, marks: { keep: shown, add, erase: [] } } });
      });
      // The draft isn't saved: every run starts from an empty answer.
      await page.route("**/api/interview/*/draft*", (route) => route.fulfill({ status: 204, body: "" }));
      await page.goto(`${origin}/interview`);
      const resume = page.getByRole("button", { name: /Back to the question/i });
      const field = page.getByRole("textbox", { name: "Your answer" });
      await Promise.race([field.waitFor({ timeout: 20000 }), resume.waitFor({ timeout: 20000 })]);
      if (await resume.isVisible()) await resume.click();
      await field.click();
      await page.keyboard.press("Meta+A");
      await page.keyboard.press("Backspace");
      await page.evaluate(() => document.fonts.ready);
      if (way === "dictated") {
        // Speak's own change to the foot (the microphone and the waveform's row in Speak's place) is not held still
        // either: the frames start once it has settled.
        await page.getByRole("button", { name: "Speak" }).click();
        await page.waitForTimeout(600);
        await page.evaluate(record);
        await page.waitForFunction((n) => window.__heard >= n, SAID.split(" ").length, { timeout: 60000 });
        // Stop's own change to the foot is not held still (on a phone the waveform's row goes at once): the frames
        // are checked up to it.
        await page.evaluate(() => {
          window.__stopAt = window.__frames.length;
        });
        await page.getByRole("button", { name: "Stop" }).click();
      } else {
        await page.evaluate(record);
        // A word at a time, with a pause after each sentence so the Librarian looks.
        for (const sentence of SAID.split(/(?<=\.) /)) {
          for (const word of sentence.split(" "))
            await page.evaluate((w) => document.execCommand("insertText", false, w), `${word} `);
          await page.waitForTimeout(1600);
        }
      }
      await page
        .waitForFunction(
          (n) => document.querySelectorAll('.lib-note .lib-hand[data-life="resting"]').length >= n,
          MARKS.length,
          { timeout: 30000 },
        )
        .catch(() => undefined);
      await page.waitForTimeout(800);
      const frames = await page.evaluate(() => {
        window.__stop = true;
        return window.__frames.slice(0, window.__stopAt ?? window.__frames.length);
      });

      // One view.
      // Below 500px tall a page scrolls by the short-window rule (docs/design/system.md, "Short windows"), the box at its
      // least height.
      check("the page scrolled", height < 500 || frames.every((frame) => frame.page === 0));
      const last = frames.at(-1);
      const end = await page.evaluate(() => {
        const box = document.querySelector(".lib-box");
        return {
          scrolls: box.scrollHeight > box.clientHeight + 1,
          atEnd: box.scrollHeight - box.scrollTop - box.clientHeight,
        };
      });
      check("the long answer doesn't scroll inside the box", end.scrolls);
      check(`the box isn't at the end of the words (${end.atEnd.toFixed(0)}px short)`, end.atEnd <= 2);

      // Nothing hops.
      const speed = way === "reduced" ? Number.POSITIVE_INFINITY : EASED_SPEED;
      const worst = {
        line: 0,
        rise: 0,
        box: Number.NEGATIVE_INFINITY,
        foot: Number.NEGATIVE_INFINITY,
        scrollBack: 0,
      };
      for (let index = 1; index < frames.length; index++) {
        const [before, after] = [frames[index - 1], frames[index]];
        // Never less than a frame's time, at 60 frames a second, plus a pixel: WebKit's uneven frames overshoot by a
        // fraction now and then, where a snap is a whole line.
        const step = speed * Math.max(1000 / 60, after.at - before.at) + 1;
        // The last line is still being written (and, dictating, revised): only the lines above it are held still.
        const held = Math.min(before.lines.length, after.lines.length) - 1;
        for (let line = 0; line < held; line++) {
          const moved = after.lines[line] - before.lines[line];
          worst.line = Math.max(worst.line, moved - step);
          worst.rise = Math.min(worst.rise, moved);
        }
        worst.box = Math.max(worst.box, Math.abs(after.height - before.height) - step);
        worst.foot = Math.max(worst.foot, Math.abs(after.foot - before.foot) - step);
        worst.scrollBack = Math.min(worst.scrollBack, after.scroll - before.scroll);
      }
      check(`a line jumped ${worst.line.toFixed(1)}px past an eased step`, worst.line <= 0);
      check(`a line rose ${(-worst.rise).toFixed(1)}px`, worst.rise >= -0.5);
      check(`the box jumped ${worst.box.toFixed(1)}px past an eased step`, worst.box <= 0);
      check(`the foot jumped ${worst.foot.toFixed(1)}px past an eased step`, worst.foot <= 0);
      check(`the box scrolled back ${(-worst.scrollBack).toFixed(1)}px`, worst.scrollBack >= -0.5);
      check(
        "the spectacles moved",
        frames.every((frame) => Math.abs(frame.specs - frames[0].specs) < 0.5),
      );
      check(
        "the foot rose",
        frames.every((frame, index) => index === 0 || frame.foot >= frames[index - 1].foot - 0.5),
      );

      // The ink, at rest, with the box scrolled to the top so every note is in view.
      await page.evaluate(() => {
        document.querySelector(".lib-box").scrollTop = 0;
      });
      await page.waitForTimeout(200);
      const { lines, marks } = await page.evaluate(ink);
      const notes = marks.filter((mark) => mark.note);
      check(`${notes.length} of ${MARKS.length} notes written`, notes.length === MARKS.length);
      const overlap = (a, b) => a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
      for (const [index, a] of notes.entries())
        for (const b of notes.slice(index + 1))
          check(`notes ${a.id} and ${b.id} overlap`, !overlap(a.note, b.note));
      for (const mark of notes) {
        const own = lines.find((line) => line.top >= mark.note.bottom - 12);
        const above = lines[lines.indexOf(own) - 1];
        const below = own.top - mark.note.bottom;
        const over = above ? mark.note.top - above.bottom : null;
        table.push(
          `${tag}\t${mark.id}\tabove ${over === null ? "first line" : over.toFixed(1)}\tbelow ${below.toFixed(1)}`,
        );
        if (above)
          check(
            `the ${mark.id} note sits nearer the line above (${over.toFixed(1)} vs ${below.toFixed(1)})`,
            below < over,
          );
      }
      for (const mark of marks.filter((each) => each.loop)) {
        const own = lines.find((line) => line.bottom >= mark.loop.top && line.top <= mark.loop.bottom);
        const index = lines.indexOf(own);
        const [above, below] = [lines[index - 1], lines[index + 1]];
        if (above) check("a loop runs into the line above", mark.loop.top >= above.bottom - 1);
        if (below) check("a loop runs into the line below", mark.loop.bottom <= below.top + 1);
        for (const note of notes) check("a loop runs into a note", !overlap(mark.loop, note.note));
      }
      console.log(`${tag}: ${frames.length} frames, last box ${last.height.toFixed(0)}px`);
      await context.close();
    }
  await browser.close();
}

console.log(table.join("\n"));
if (failures.length) {
  console.log(`\n${failures.length} failed:\n  ${failures.join("\n  ")}`);
  process.exit(1);
}
console.log("\nall passed");
