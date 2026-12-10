import { useEffect, useLayoutEffect, useRef, useState } from "react";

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

let checked: Promise<string[]> | null = null;

/** Only the examples the server checked against the shelf (each finds a book), or none: never the built-in list. */
export function loadCheckedExamples(): Promise<string[]> {
  if (!checked) {
    checked = fetch("/api/discovery/examples", { credentials: "same-origin" })
      .then((response) => (response.ok ? response.json() : null))
      .then((data: { examples?: string[] } | null) => {
        // A failed fetch is asked again next time, not remembered as "no examples".
        if (!data) checked = null;
        return data?.examples ?? [];
      })
      .catch(() => {
        checked = null;
        return [];
      });
  }
  return checked;
}

/** The examples from config, already checked against the shelf; the built-in list if they can't be had. */
export function loadExamples(): Promise<string[]> {
  return loadCheckedExamples().then((examples) => (examples.length ? examples : FALLBACK_EXAMPLES));
}

/** The examples whose whole line fits `room` px in the prompt's font: never cut off (UI Design 2026-12-08). With no
 *  way to measure (a test's DOM), all of them. With none that fits, none: the field is left empty rather than show a
 *  line cut short against the dozing spectacles (UI Design re-check 12-08). */
export function fitting(examples: string[], element: HTMLElement, room: number): string[] {
  if (!room) return examples;
  const context = document.createElement("canvas").getContext?.("2d");
  if (!context) return examples;
  const style = getComputedStyle(element);
  context.font = style.font;
  // Its ink, not its advance: an italic line's last glyph reaches past it. And the prompt's own room on each side.
  const sides = (Number.parseFloat(style.paddingLeft) || 0) + (Number.parseFloat(style.paddingRight) || 0);
  const wide = (example: string) => {
    const line = context.measureText(`Ask anything, like “${example}”`);
    return Math.max(line.width, line.actualBoundingBoxRight ?? 0) + sides;
  };
  return examples.filter((example) => wide(example) <= room);
}

export function Prompt() {
  const [examples, setExamples] = useState<string[]>(FALLBACK_EXAMPLES);
  const [shown, setShown] = useState<string[]>(FALLBACK_EXAMPLES);
  const [at, setAt] = useState(0);
  const element = useRef<HTMLSpanElement>(null);

  // Measured against the room the field leaves it, again when that changes (the field grows as search opens).
  useLayoutEffect(() => {
    const node = element.current;
    const room = node?.parentElement;
    if (!node || !room) return;
    // Measured as the field glides open (every frame its width changes), but drawn again only when what fits changes.
    const field = node.closest("label");
    const measure = () => {
      // Not while the field glides open or shut: once, at its end size (glide.ts).
      if (field?.hasAttribute("data-gliding")) return;
      const fits = fitting(examples, node, room.clientWidth);
      setShown((now) =>
        now.length === fits.length && now.every((one, index) => one === fits[index]) ? now : fits,
      );
    };
    measure();
    // The serif may still be loading: measured again once it has.
    void document.fonts?.ready.then(measure);
    if (typeof ResizeObserver === "undefined") return;
    field?.addEventListener("glideend", measure);
    const observer = new ResizeObserver(measure);
    observer.observe(room);
    return () => {
      observer.disconnect();
      field?.removeEventListener("glideend", measure);
    };
  }, [examples]);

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

  const example = shown[at % shown.length] ?? "";
  const before = at > 0 ? (shown[(at - 1) % shown.length] ?? "") : "";
  // Still rendered when empty, so it is measured again if the room grows (the spectacles wake and leave the field).
  if (!shown.length) return <span className="sh-prompt" aria-hidden="true" ref={element} data-empty />;
  return (
    <span className="sh-prompt" aria-hidden="true" ref={element}>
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
