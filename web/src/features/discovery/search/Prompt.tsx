import { useEffect, useState } from "react";

// The empty field's prompt (system.md, "The prompt"): Ask anything, like "…", the example changing every 5 seconds.
// The old one rises and fades, the new one rises in; "Ask anything, like" never moves. It waits while the tab is
// hidden. Screen readers hear only "Ask anything", from the field's own name.

/** Until the server's list arrives; the server drops any example that finds no book (system.md: in config). */
export const FALLBACK_EXAMPLES = [
  "starting a nonprofit",
  "I hate pitching",
  "how do I leave pre-med?",
  "alumni in law",
  "grant writing",
  "taking a year off",
  "first in my family",
  "robotics in Cleveland",
];
export const EXAMPLE_MS = 5000;

let kept: Promise<string[]> | null = null;

/** The examples from config, already checked against the shelf; the built-in list if they can't be had. */
export function loadExamples(): Promise<string[]> {
  if (!kept) {
    kept = fetch("/api/discovery/examples", { credentials: "same-origin" })
      .then((response) => (response.ok ? response.json() : null))
      .then((data: { examples?: string[] } | null) =>
        data?.examples?.length ? data.examples : FALLBACK_EXAMPLES,
      )
      .catch(() => FALLBACK_EXAMPLES);
  }
  return kept;
}

export function Prompt() {
  const [examples, setExamples] = useState<string[]>(FALLBACK_EXAMPLES);
  const [at, setAt] = useState(0);

  useEffect(() => {
    let live = true;
    void loadExamples().then((found) => {
      if (live) setExamples(found);
    });
    return () => {
      live = false;
    };
  }, []);

  useEffect(() => {
    const timer = setInterval(() => {
      if (document.visibilityState === "visible") setAt((now) => now + 1);
    }, EXAMPLE_MS);
    return () => clearInterval(timer);
  }, []);

  const example = examples[at % examples.length] ?? "";
  const before = at > 0 ? (examples[(at - 1) % examples.length] ?? "") : "";
  return (
    <span className="sh-prompt" aria-hidden="true">
      Ask anything, like “
      <span className="sh-prompt-swap">
        {before && (
          <span className="sh-prompt-example" data-leaving key={`out-${at}`}>
            {before}
          </span>
        )}
        <span className="sh-prompt-example" data-new={at > 0 || undefined} key={`in-${at}`}>
          {example}
        </span>
      </span>
      ”
    </span>
  );
}
