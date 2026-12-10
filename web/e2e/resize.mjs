// Does every page follow the window? Each page is loaded at 1440 × 900 and resized live through eight windows, down
// to a phone on its side and back up, in Chrome and WebKit. At each size it checks, both after the live resize and
// after a fresh load at that size:
//   - nothing runs wider than the window (no sideways scroll);
//   - the page's main elements are inside the window's width, and the pairs that must stay apart don't overlap;
//   - the main action is on the first screen, where the design puts it there (`first`, down to a height);
//   - after the live resize, every main element is where a fresh load at that size puts it, and as wide (within
//     2px), so nothing placed by measuring once is left behind.
//
//   TROVE_ORIGIN=http://localhost:5173 TROVE_SESSION=<token> npm --prefix web run test:resize
//
// It runs against an app you have running (python3 scripts/dev.py). Signed-in pages need sign-in tokens, each for a
// member in a particular state; a page whose token (or id) isn't given is skipped:
//   TROVE_SESSION            a member with a book on the shelf (My book, settings, checkouts, past meets)
//   TROVE_SESSION_NEW        a member with no book and no interview (the no-book card, the interview's welcome)
//   TROVE_SESSION_INTERVIEW  a member part way through the interview (the question and the answer box)
//   TROVE_SESSION_CHOOSING   a member at the book reveal, choosing a title (stage "choosing")
//   TROVE_SESSION_REVIEWING  a member reading their new book before it goes on the shelf (stage "reviewing")
//   TROVE_CHECKOUT           a checkout of TROVE_SESSION's member (the checkout room)
//   TROVE_BOOK               a book on the shelf to open (default: the first book on the shelf)
// Chrome and WebKit are Playwright's own (npx playwright-core install chromium webkit). Motion is
// reduced, so the measures are of pages at rest. ENGINES=chromium (or webkit) runs one; PAGES=shelf,lost runs some.
// Exits 1 when any check fails.

import { chromium, webkit } from "playwright-core";

const origin = process.env.TROVE_ORIGIN ?? "http://localhost:5173";
// Playwright's own headless Chromium unless CHROME_PATH names a browser: the installed Chrome app shows on the
// screen and takes focus on macOS, even headless.
const CHROME = process.env.CHROME_PATH;
const engines = (process.env.ENGINES ?? "chromium,webkit").split(",");
const only = process.env.PAGES?.split(",");
const tokens = {
  member: process.env.TROVE_SESSION,
  new: process.env.TROVE_SESSION_NEW,
  interview: process.env.TROVE_SESSION_INTERVIEW,
  choosing: process.env.TROVE_SESSION_CHOOSING,
  reviewing: process.env.TROVE_SESSION_REVIEWING,
};

// The windows: desktop sizes down to a short laptop window, two phones, a phone on its side.
const SIZES = [
  [1440, 900],
  [1280, 720],
  [1024, 640],
  [900, 600],
  [800, 500],
  [390, 664],
  [375, 560],
  [844, 390],
];
// Down through them all, then back up: each size is reached from a bigger and from a smaller one.
const WALK = [...SIZES.slice(1), ...SIZES.slice(0, -1).reverse()];

/**
 * Each page: who sees it, where, the main elements (`main`, by selector; the first match), the pairs that must not
 * overlap (`apart`), and what must be on the first screen (`first`: [selector, the lowest window height it applies
 * to]). `ready` is a selector that shows the page has drawn. `open` does something first (opens the book).
 */
function pages(book) {
  const auth = (path, title) => ({
    path,
    ready: ".auth-title",
    main: [".auth-top", ".auth-stand .b3-front", ".auth-title", ".auth-form .field"],
    apart: [
      [".auth-stand .b3-front", ".auth-title"],
      [".auth-stand .b3-front", ".auth-form .field"],
      [".auth-top", ".auth-title"],
    ],
    first: [[".auth-title", 0]],
    title,
  });
  const shelf = {
    path: "/",
    ready: ".feature .page-title",
    main: [
      ".top-bar",
      ".feature .page-title",
      ".feature-book .book",
      ".feature-action .button",
      ".feature",
      ".shelf-name",
    ],
    apart: [
      [".feature .page-title", ".feature-book .book"],
      [".feature-action .button", ".feature-book .book"],
      [".feature", ".shelf-name"],
    ],
    first: [[".feature-action .button", 0]],
  };
  return {
    "shelf-out": { ...shelf },
    "shelf-in": { ...shelf, who: "member" },
    "reader-out": book && {
      path: `/books/${book}`,
      ready: "dialog[open]",
      main: ["dialog[open] .br-book, dialog[open] .pr-room", "dialog[open] .button-primary"],
      inside: ["dialog[open] .br-book, dialog[open] .pr-room"],
      first: [["dialog[open] .button-primary", 0]],
    },
    "reader-in": book && {
      who: "member",
      path: `/books/${book}`,
      ready: "dialog[open]",
      main: ["dialog[open] .br-book, dialog[open] .pr-room", "dialog[open] .button-primary"],
      inside: ["dialog[open] .br-book, dialog[open] .pr-room"],
      first: [["dialog[open] .button-primary", 0]],
    },
    "sign-in": auth("/sign-in"),
    "sign-up": auth("/sign-up"),
    verify: auth("/verify"),
    reset: auth("/reset-password"),
    terms: {
      path: "/terms",
      ready: ".legal-title",
      main: [".legal-title", ".legal-switch"],
      first: [[".legal-switch", 0]],
    },
    privacy: {
      path: "/privacy",
      ready: ".legal-title",
      main: [".legal-title", ".legal-switch"],
      first: [[".legal-switch", 0]],
    },
    lost: {
      path: "/no-such-page",
      ready: ".err-line",
      main: [".err-line", ".err-ways", ".err-lib"],
      apart: [
        [".err-lib", ".err-line"],
        [".err-lib", ".err-ways .button:last-child"],
      ],
      first: [
        [".err-ways .button", 0],
        [".err-lib", 500],
      ],
    },
    "my-book": {
      who: "member",
      path: "/my-book",
      ready: ".mb-title",
      main: [".mb-title", ".mb-switch", ".mb-own"],
    },
    // Its place depends on the page of the book showing above it, which a window narrowed from a desktop keeps
    // (a fresh phone opens on the cover): so it isn't compared with a fresh load (`same`).
    settings: {
      who: "member",
      path: "/my-book#settings",
      ready: ".set-title",
      main: [".set-title", ".set-card"],
      same: [],
    },
    "no-book": {
      who: "new",
      path: "/my-book",
      ready: ".mb-nb",
      main: [".mb-title", ".mb-nb-mark", ".mb-nb-say", ".mb-nb .button-primary"],
      apart: [[".mb-nb-mark", ".mb-nb-say"]],
      first: [[".mb-nb .button-primary", 500]],
    },
    welcome: {
      who: "new",
      path: "/interview",
      ready: ".wl-card",
      main: [".wl-mark", ".wl-say", ".wl-card", ".wl-foot .button-primary"],
      apart: [
        [".wl-mark", ".wl-say"],
        [".wl-say", ".wl-card"],
      ],
      first: [[".wl-foot .button-primary", 600]],
    },
    question: {
      who: "interview",
      path: "/interview",
      // A member back after a while is welcomed first: on to the question.
      open: async (page) => {
        const back = page.locator(".wl-back .button-primary");
        if (await back.count()) await back.click();
        await page.waitForSelector(".lib-card", { timeout: 10_000 });
      },
      ready: ".wl-back, .lib-card",
      main: [".iv-qmark", ".iv-q", ".lib-card", ".lib-afoot .button-primary"],
      apart: [[".iv-q", ".lib-card"]],
      first: [[".lib-afoot .button-primary", 500]],
    },
    "title-pick": {
      who: "choosing",
      path: "/interview",
      ready: ".br1-side",
      main: [".br1-stage .b3-front", ".br1-say", ".br1-go .button-primary"],
      apart: [
        [".br1-stage .b3-front", ".br1-say"],
        [".br1-stage .b3-front", ".br1-go .button-primary"],
      ],
      inside: [".br1-stage .b3-front"],
      first: [[".br1-go .button-primary", 600]],
    },
    review: {
      who: "reviewing",
      path: "/interview",
      ready: ".rv-under",
      main: [".rv-open", ".rv-under .button-primary"],
    },
    checkouts: { who: "member", path: "/checkouts", ready: ".ix-h", main: [".ix-h", ".pm-head"] },
    // The room is a fixed-height app view: the thread's head and the composer always on screen, the rail scrolling
    // on its own on a desktop.
    room: process.env.TROVE_CHECKOUT && {
      who: "member",
      path: `/checkouts/${process.env.TROVE_CHECKOUT}`,
      ready: ".cmp",
      main: [".th-hd, .cp-ph", ".cmp"],
      apart: [
        [".cd-title", ".cd-go"],
        [".th-hd, .cp-ph", ".cmp"],
      ],
      first: [[".cmp", 0]],
    },
    "past-meets": { who: "member", path: "/past-meets", ready: ".ix-h", main: [".ix-h", ".pm-book"] },
  };
}

// ---------- Measuring, in the page ----------
function measure({ main, apart = [], first = [], inside = [] }) {
  const pick = (selector) => {
    for (const element of document.querySelectorAll(selector)) {
      const box = element.getBoundingClientRect();
      const style = getComputedStyle(element);
      if (box.width && box.height && style.visibility !== "hidden") return element;
    }
    return null;
  };
  const box = (element) => {
    const r = element.getBoundingClientRect();
    return {
      x: r.left + scrollX,
      y: r.top + scrollY,
      w: r.width,
      h: r.height,
      top: r.top,
      bottom: r.bottom,
      left: r.left,
      right: r.right,
    };
  };
  const width = document.documentElement.clientWidth;
  const height = innerHeight;
  const found = {};
  for (const selector of new Set([...main, ...apart.flat(), ...first.map(([s]) => s), ...inside])) {
    const element = pick(selector);
    found[selector] = element ? box(element) : null;
  }
  const problems = [];
  const over = document.documentElement.scrollWidth - width;
  if (over > 1) problems.push(`the page runs ${over}px wider than the window`);
  for (const selector of main) {
    const b = found[selector];
    if (!b) {
      problems.push(`${selector} is missing`);
      continue;
    }
    if (b.left < -1 || b.right > width + 1)
      problems.push(`${selector} runs past the window's side (${Math.round(b.left)}–${Math.round(b.right)})`);
  }
  for (const selector of inside) {
    const b = found[selector];
    if (b && (b.top < -1 || b.bottom > height + 1))
      problems.push(`${selector} is cut off (${Math.round(b.top)}–${Math.round(b.bottom)} of ${height})`);
  }
  for (const [a, b] of apart) {
    const p = found[a];
    const q = found[b];
    if (!p || !q) continue;
    const across = Math.min(p.right, q.right) - Math.max(p.left, q.left);
    const down = Math.min(p.bottom, q.bottom) - Math.max(p.top, q.top);
    if (across > 2 && down > 2)
      problems.push(`${a} and ${b} overlap (${Math.round(across)} × ${Math.round(down)}px)`);
  }
  for (const [selector, from] of first) {
    const b = found[selector];
    if (b && height >= from && b.bottom > height + 1)
      problems.push(`${selector} is below the first screen (${Math.round(b.bottom)} of ${height})`);
  }
  return { found, problems };
}

async function settle(page) {
  // Two frames after the last change, and the fonts and pictures in: a resize's own measures have run.
  await page.evaluate(
    () =>
      new Promise((done) => {
        document.fonts.ready.then(() => requestAnimationFrame(() => requestAnimationFrame(done)));
      }),
  );
  await page.waitForTimeout(350);
  await page.evaluate(() => scrollTo(0, 0));
  await page.waitForTimeout(100);
}

async function load(context, test, url) {
  const page = await context.newPage();
  await page.goto(url);
  // Any match drawn, not only the first: a page can hold a copy it isn't showing.
  await page.waitForFunction(
    (selector) =>
      [...document.querySelectorAll(selector)].some((element) => element.getBoundingClientRect().width > 0),
    test.ready,
    { timeout: 15_000 },
  );
  if (test.open) await test.open(page);
  await page.waitForTimeout(800);
  return page;
}

// ---------- Run ----------
let failed = 0;
const summary = [];
for (const engine of engines) {
  const browser = await (engine === "webkit" ? webkit.launch() : chromium.launch({ executablePath: CHROME }));
  // The book to open, if none is given: the first on the shelf.
  let book = process.env.TROVE_BOOK;
  if (!book) {
    const context = await browser.newContext();
    const page = await context.newPage();
    const response = await page.request.get(`${origin}/api/books?limit=1`).catch(() => null);
    const json = response?.ok() ? await response.json().catch(() => null) : null;
    book = (Array.isArray(json) ? json[0] : (json?.books?.[0] ?? json?.items?.[0]))?.id ?? null;
    await context.close();
  }
  for (const [name, test] of Object.entries(pages(book))) {
    if (only && !only.includes(name)) continue;
    if (!test) {
      summary.push(`${engine} ${name}: skipped (no id given)`);
      continue;
    }
    if (test.who && !tokens[test.who]) {
      summary.push(`${engine} ${name}: skipped (no sign-in token for this member)`);
      continue;
    }
    const context = async (width, height) => {
      const made = await browser.newContext({ viewport: { width, height }, reducedMotion: "reduce" });
      if (test.who)
        await made.addCookies([
          { name: "trove_session", value: tokens[test.who], domain: new URL(origin).hostname, path: "/" },
        ]);
      return made;
    };
    // What the page measures by: plain data (the page can't take `open`).
    const shape = { main: test.main, apart: test.apart, first: test.first, inside: test.inside };
    const problems = [];
    let live;
    let liveContext;
    try {
      liveContext = await context(1440, 900);
      live = await load(liveContext, test, origin + test.path);
      for (const [width, height] of WALK) {
        await live.setViewportSize({ width, height });
        await settle(live);
        const after = await live.evaluate(measure, shape);
        const freshContext = await context(width, height);
        const fresh = await load(freshContext, test, origin + test.path);
        await settle(fresh);
        const loaded = await fresh.evaluate(measure, shape);
        await freshContext.close();
        const at = `${width}×${height}`;
        for (const problem of loaded.problems) problems.push(`${at} loaded: ${problem}`);
        for (const problem of after.problems)
          if (!loaded.problems.includes(problem)) problems.push(`${at} resized: ${problem}`);
        for (const selector of test.same ?? test.main) {
          const a = after.found[selector];
          const b = loaded.found[selector];
          if (!a || !b) continue;
          // Place and width: a height can differ by what is showing (My book opens a phone on its cover, a window
          // narrowed from a desktop on the page it was at), which isn't the layout's doing.
          const off = Math.max(Math.abs(a.x - b.x), Math.abs(a.y - b.y), Math.abs(a.w - b.w));
          if (off > 2)
            problems.push(
              `${at} resized: ${selector} is ${Math.round(off)}px from where a fresh load puts it`,
            );
        }
      }
    } catch (error) {
      problems.push(`didn't run: ${String(error.message ?? error).split("\n")[0]}`);
    } finally {
      await liveContext?.close();
    }
    const unique = [...new Set(problems)];
    if (unique.length) failed += 1;
    summary.push(`${engine} ${name}: ${unique.length ? `FAIL\n    ${unique.join("\n    ")}` : "ok"}`);
    console.log(summary.at(-1));
  }
  // The phone's menu, open, as the window widens past the phone layout: it goes, and the page works again.
  if (tokens.member && (!only || only.includes("menu"))) {
    const context = await browser.newContext({
      viewport: { width: 390, height: 664 },
      reducedMotion: "reduce",
    });
    await context.addCookies([
      { name: "trove_session", value: tokens.member, domain: new URL(origin).hostname, path: "/" },
    ]);
    const page = await context.newPage();
    const problems = [];
    try {
      await page.goto(`${origin}/checkouts`);
      await page.locator(".menu-button").first().click();
      await page.waitForSelector(".phone-menu");
      await page.setViewportSize({ width: 1024, height: 640 });
      await settle(page);
      if (await page.locator(".phone-menu").count())
        problems.push("1024×640 resized: the phone menu is still open");
      if (await page.locator(".shell-room[inert]").count())
        problems.push("1024×640 resized: the page is still inert");
    } catch (error) {
      problems.push(`didn't run: ${String(error.message ?? error).split("\n")[0]}`);
    }
    await context.close();
    if (problems.length) failed += 1;
    summary.push(`${engine} menu: ${problems.length ? `FAIL\n    ${problems.join("\n    ")}` : "ok"}`);
    console.log(summary.at(-1));
  }
  await browser.close();
}
console.log(`\n${summary.length} runs, ${failed} failing`);
process.exit(failed ? 1 : 0);
