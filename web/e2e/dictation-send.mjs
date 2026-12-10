// Send while dictating (Josef, 2026-12-09), in Chrome and WebKit at 1440 and 390. A scripted recognizer says an
// answer a word at a time, final results every few words and the rest still interim; like Chrome, when stopped it
// settles the words in flight only after a moment (400ms) and then ends. Mid-sentence the member presses Send once,
// then again and with the keyboard. It asserts that exactly one answer is sent, after the last words landed, holding
// the typed words and every word said, in order; and that listening has stopped. The sent answer is caught on its
// way, so the interview doesn't move on.
//
//   TROVE_ORIGIN=http://localhost:5173 TROVE_SESSION_INTERVIEW=<token of a member at a question> \
//     npm --prefix web run test:dictation-send
//
// Exits 1 when any check fails.

import { chromium, webkit } from "playwright-core";

const origin = process.env.TROVE_ORIGIN ?? "http://localhost:5173";
const token = process.env.TROVE_SESSION_INTERVIEW;
if (!token)
  throw new Error("Set TROVE_SESSION_INTERVIEW to the sign-in token of a member at an interview question.");
const CHROME = process.env.CHROME_PATH;
const engines = (process.env.ENGINES ?? "chromium,webkit").split(",");
const widths = (process.env.WIDTHS ?? "1440,390").split(",").map(Number);

const TYPED = "Typed first.";
const SAID =
  "We counted every shelf on Fridays before the trucks came and it took two hours until we put labels on the bins";
// The settling after stop(), as slow as Chrome gets.
const SETTLE_MS = 400;

function scriptedRecognizer([said, settleMs]) {
  const words = said.split(" ");
  window.__heard = 0;
  window.__stopped = null;
  class Recognition {
    start() {
      this.pending = [];
      this.timer = setInterval(() => {
        if (window.__heard >= words.length) return;
        this.pending.push(words[window.__heard++]);
        const isFinal = this.pending.length >= 6;
        this.onresult?.({
          resultIndex: 0,
          results: [{ isFinal, 0: { transcript: this.pending.join(" ") } }],
        });
        if (isFinal) this.pending = [];
      }, 120);
    }
    stop() {
      clearInterval(this.timer);
      window.__stopped = performance.now();
      // The words in flight, and any not yet said, arrive as one final result a moment later; then the end.
      setTimeout(() => {
        const rest = [...this.pending, ...words.slice(window.__heard)];
        window.__heard = words.length;
        if (rest.length)
          this.onresult?.({
            resultIndex: 0,
            results: [{ isFinal: true, 0: { transcript: rest.join(" ") } }],
          });
        window.__settled = performance.now();
        this.onend?.();
      }, settleMs);
    }
    abort() {
      clearInterval(this.timer);
    }
  }
  window.SpeechRecognition = Recognition;
}

const failures = [];
for (const engine of engines) {
  const browser =
    engine === "webkit" ? await webkit.launch() : await chromium.launch({ executablePath: CHROME });
  for (const width of widths) {
    const tag = `${engine} ${width}`;
    const check = (name, ok, detail = "") => {
      console.log(`${ok ? "ok  " : "FAIL"} ${tag}: ${name}${detail ? ` (${detail})` : ""}`);
      if (!ok) failures.push(`${tag}: ${name}`);
    };
    const context = await browser.newContext({ viewport: { width, height: width > 500 ? 900 : 844 } });
    await context.addCookies([
      { name: "trove_session", value: token, domain: new URL(origin).hostname, path: "/" },
    ]);
    await context.addInitScript(scriptedRecognizer, [SAID, SETTLE_MS]);
    const page = await context.newPage();
    // The Librarian reads along but has nothing to say; the answer is caught and the question stays.
    await page.route("**/api/interview/notes", (route) =>
      route.fulfill({ json: { silent: true, marks: { keep: [], add: [], erase: [] } } }),
    );
    const sent = [];
    await page.route("**/api/interview/answers", async (route) => {
      const at = await page.evaluate(() => performance.now()).catch(() => null);
      sent.push({ body: JSON.parse(route.request().postData() ?? "{}"), at });
      const current = await route.fetch({
        url: route
          .request()
          .url()
          .replace(/\/answers$/, ""),
        method: "GET",
      });
      return route.fulfill({ response: current });
    });
    await page.goto(`${origin}/interview`);
    const resume = page.getByRole("button", { name: /Back to the question/i });
    const field = page.getByRole("textbox", { name: "Your answer" });
    await Promise.race([field.waitFor({ timeout: 20000 }), resume.waitFor({ timeout: 20000 })]);
    if (await resume.isVisible()) await resume.click();
    await field.click();
    await page.keyboard.press("ControlOrMeta+A");
    await page.keyboard.press("Backspace");
    await page.keyboard.type(TYPED);

    await page.getByRole("button", { name: "Speak" }).click();
    // Mid-sentence: some words final, some still interim, most not said yet.
    await page.waitForFunction(() => window.__heard >= 9, null, { timeout: 20000 });
    const send = page.getByRole("button", { name: "Send answer" });
    check("Send can be pressed while listening", await send.isEnabled());
    await send.click();
    // Pressed again, and with the keyboard, while the last words are still on their way (Playwright's own click
    // would wait for the first send to finish).
    await page.evaluate(() => {
      const button = [...document.querySelectorAll("button")].find(
        (b) => b.getAttribute("aria-label") === "Send answer",
      );
      button?.click();
      document.activeElement?.dispatchEvent(
        new KeyboardEvent("keydown", { key: "Enter", ctrlKey: true, bubbles: true }),
      );
      window.__busyMidway = button?.getAttribute("aria-busy");
    });
    check(
      "Send shows it is on its way",
      (await send.getAttribute("aria-busy")) === "true" || sent.length > 0,
    );
    await page.waitForTimeout(SETTLE_MS + 1200);

    const times = await page.evaluate(() => ({ stopped: window.__stopped, settled: window.__settled }));
    check("one tap sends one answer", sent.length === 1, `${sent.length} sent`);
    const answer = sent[0]?.body.answer ?? "";
    check(
      "the answer holds the typed words and every word said, in order",
      answer === `${TYPED} ${SAID}`,
      answer,
    );
    check(
      "it went after the last words landed, not before",
      sent[0]?.at != null && times.settled != null && sent[0].at >= times.settled,
      `settled ${Math.round(times.settled - times.stopped)}ms after stop, sent ${Math.round(sent[0]?.at - times.stopped)}ms after`,
    );
    check("listening has stopped", (await page.getByRole("button", { name: "Stop" }).count()) === 0);
    await context.close();
  }
  await browser.close();
}
console.log(failures.length ? `${failures.length} failed` : "all passed");
process.exit(failures.length ? 1 : 0);
