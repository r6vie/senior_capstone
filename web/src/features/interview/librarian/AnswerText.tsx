import {
  type ClipboardEvent,
  type KeyboardEvent,
  type Ref,
  useCallback,
  useImperativeHandle,
  useLayoutEffect,
  useRef,
} from "react";

// The answer field. It's an editable block of plain text rather than a textarea, because the Librarian
// needs one line to open for a note above a marked phrase (LibParts, "Where notes sit"), and a textarea's
// lines are all one height. The text itself is all the member's: marks are drawn on a layer above it,
// and the only thing inside the field is a span around each marked phrase, so its line can open.

export interface Span {
  id: string;
  start: number;
  end: number;
  /** What's drawn on it, so the field can grey a struck word and open the right height. "live" is the words still
   *  being heard while the member dictates: greyed, and never marked. */
  move?: string;
}

/** The span id of the words still being heard. */
export const LIVE = "live";

export interface Rect {
  left: number;
  top: number;
  width: number;
  height: number;
}

export interface AnswerTextHandle {
  focus(): void;
  element(): HTMLDivElement | null;
  /** Where the caret is in the text, or null when the field doesn't have it. */
  caret(): number | null;
  /** Puts the caret at this place in the text, with the field focused. */
  placeCaret(at: number): void;
}

interface Props {
  id: string;
  value: string;
  placeholder?: string;
  /** The marked phrases, in reading order, never overlapping. */
  spans: Span[];
  /** Phrases whose line is open for a note. */
  open: ReadonlySet<string>;
  onChange: (text: string) => void;
  onPaste?: (pasted: string) => void;
  onKeyDown?: (event: KeyboardEvent<HTMLDivElement>) => void;
  /** Where each phrase is now, line by line, relative to the field's box. */
  onLayout?: (rects: Map<string, Rect[]>) => void;
  handle?: Ref<AnswerTextHandle>;
  invalid?: boolean;
  labelledBy?: string;
  /** A field that can't be typed in. */
  readOnly?: boolean;
}

/** Safari, and every browser on an iPhone, draws the caret as tall as its line: on a line opened for a note, that is
 *  the note's room too. Chrome and Firefox draw it as tall as the words. */
function tallCaret(): boolean {
  const agent = typeof navigator === "undefined" ? "" : navigator.userAgent;
  // jsdom says AppleWebKit too but can't measure a range, so it keeps the native caret.
  const measures = typeof Range !== "undefined" && typeof Range.prototype.getClientRects === "function";
  return measures && /AppleWebKit/.test(agent) && !/Chrome\/|Chromium|Edg\//.test(agent);
}

function supportsPlainText(): boolean {
  const probe = document.createElement("div");
  try {
    probe.contentEditable = "plaintext-only";
  } catch {
    return false;
  }
  return probe.contentEditable === "plaintext-only";
}

const BLOCKS = new Set(["DIV", "P"]);

/** Every character in the field, line breaks as "\n", however the browser wrote them. */
function rawText(root: Node): string {
  let out = "";
  const walk = (node: Node) => {
    for (const child of node.childNodes) {
      if (child.nodeType === Node.TEXT_NODE) out += child.nodeValue ?? "";
      else if (child instanceof HTMLBRElement) out += "\n";
      else if (child instanceof HTMLElement) {
        if (BLOCKS.has(child.tagName) && out && !out.endsWith("\n")) out += "\n";
        walk(child);
      }
    }
  };
  walk(root);
  return out;
}

/** The text as the member sees it. A line break at the very end only shows as a line once something
 * follows it, so browsers keep one extra there; that one isn't the member's. */
export function textOf(root: Node): string {
  const raw = rawText(root);
  return raw.endsWith("\n") ? raw.slice(0, -1) : raw;
}

/** The DOM is exactly what `render` would make for this text and these spans. */
function canonical(root: HTMLElement, value: string, spans: Span[]): boolean {
  let at = 0;
  let index = 0;
  for (const child of root.childNodes) {
    if (child.nodeType === Node.TEXT_NODE) {
      const text = child.nodeValue ?? "";
      const next = spans[index];
      if (next && at + text.length > next.start) return false;
      at += text.length;
    } else if (child instanceof HTMLSpanElement && child.dataset.mk) {
      const span = spans[index];
      const text = child.textContent ?? "";
      if (!span || child.dataset.mk !== span.id || at !== span.start) return false;
      if (child.childNodes.length !== 1 || at + text.length !== span.end) return false;
      at += text.length;
      index++;
    } else if (child instanceof HTMLBRElement) {
      at += 1;
    } else return false;
  }
  return index === spans.length && textOf(root) === value;
}

function render(root: HTMLElement, value: string, spans: Span[]) {
  // A marked phrase keeps its element across renders, and with it its opened line: a new element would start closed
  // and ease open again, so the words after it would bob on every word dictated (Josef, 2026-12-08). It never even
  // leaves the page: an element taken out and put back loses the easing of its line opening, which then snaps open.
  // Only the words around the marks are replaced.
  const kept = new Map<string, HTMLSpanElement>();
  for (const element of root.querySelectorAll<HTMLSpanElement>("span[data-mk]"))
    if (element.dataset.mk) kept.set(element.dataset.mk, element);
  const wanted = new Set(spans.map((span) => span.id));
  for (const child of [...root.childNodes])
    if (!(child instanceof HTMLSpanElement && child.dataset.mk && wanted.has(child.dataset.mk)))
      child.remove();
  // The marks left must already be in reading order; if not (never in practice), they are put back in order.
  const order = spans.map((span) => span.id).filter((id) => kept.get(id)?.parentNode === root);
  const staying = [...root.children].map((element) => (element as HTMLElement).dataset.mk);
  if (order.join("\n") !== staying.join("\n")) root.replaceChildren();
  const elements = spans.map((span) => {
    const element = kept.get(span.id) ?? document.createElement("span");
    element.dataset.mk = span.id;
    element.className = span.id === LIVE ? "lib-live" : "lib-at";
    const words = value.slice(span.start, span.end);
    if (element.textContent !== words || element.childNodes.length !== 1) element.replaceChildren(words);
    return element;
  });
  // Each piece goes in before the next mark that is already on the page, or at the end.
  const before = (index: number) => {
    for (let next = index; next < elements.length; next++) {
      const element = elements[next] as HTMLSpanElement;
      if (element.parentNode === root) return element;
    }
    return null;
  };
  let at = 0;
  spans.forEach((span, index) => {
    const element = elements[index] as HTMLSpanElement;
    if (span.start > at)
      root.insertBefore(document.createTextNode(value.slice(at, span.start)), before(index));
    if (element.parentNode !== root) root.insertBefore(element, before(index + 1));
    at = span.end;
  });
  // The extra line break that lets a last empty line show (see textOf).
  const rest = value.slice(at) + (value.endsWith("\n") || value === "" ? "\n" : "");
  if (value !== "" && rest) root.append(rest);
}

function offsetOf(root: Node, node: Node, offset: number): number {
  let total = 0;
  let found = -1;
  const walk = (current: Node): boolean => {
    if (current === node && current.nodeType === Node.TEXT_NODE) {
      found = total + offset;
      return true;
    }
    if (current === node) {
      // A position between children: everything before child `offset`.
      for (let index = 0; index < offset; index++) {
        const child = current.childNodes[index];
        if (child) total += rawText(wrap(child)).length;
      }
      found = total;
      return true;
    }
    if (current.nodeType === Node.TEXT_NODE) {
      total += current.nodeValue?.length ?? 0;
      return false;
    }
    if (current instanceof HTMLBRElement) {
      total += 1;
      return false;
    }
    for (const child of current.childNodes) if (walk(child)) return true;
    return false;
  };
  walk(root);
  return found < 0 ? rawText(root).length : found;
}

function wrap(node: Node): Node {
  const holder = document.createElement("div");
  holder.append(node.cloneNode(true));
  return holder;
}

/** The DOM position for a place in the text. At the end of a marked phrase it's just after the span,
 * so the next letter typed lands outside it. */
function pointAt(root: HTMLElement, target: number): [Node, number] {
  let at = 0;
  const children = [...root.childNodes];
  for (let index = 0; index < children.length; index++) {
    const child = children[index] as Node;
    if (child instanceof HTMLBRElement) {
      if (at === target) return [root, index];
      at += 1;
      continue;
    }
    const text = child.textContent ?? "";
    if (target <= at + text.length) {
      if (child instanceof HTMLSpanElement && target === at + text.length) return [root, index + 1];
      const inner = child.nodeType === Node.TEXT_NODE ? child : (child.firstChild ?? child);
      return [inner, target - at];
    }
    at += text.length;
  }
  return [root, root.childNodes.length];
}

function caretOf(root: HTMLElement): [number, number] | null {
  const selection = window.getSelection();
  if (!selection || selection.rangeCount === 0) return null;
  const range = selection.getRangeAt(0);
  if (!root.contains(range.startContainer)) return null;
  return [
    offsetOf(root, range.startContainer, range.startOffset),
    offsetOf(root, range.endContainer, range.endOffset),
  ];
}

function setCaret(root: HTMLElement, [start, end]: [number, number]) {
  const selection = window.getSelection();
  if (!selection) return;
  const range = document.createRange();
  const [startNode, startOffset] = pointAt(root, start);
  const [endNode, endOffset] = pointAt(root, end);
  try {
    range.setStart(startNode, startOffset);
    range.setEnd(endNode, endOffset);
    selection.removeAllRanges();
    selection.addRange(range);
  } catch {
    // A position that no longer exists: leave the caret where the browser put it.
  }
}

export function AnswerText({
  id,
  value,
  placeholder,
  spans,
  open,
  onChange,
  onPaste,
  onKeyDown,
  onLayout,
  handle,
  invalid,
  labelledBy,
  readOnly,
}: Props) {
  const root = useRef<HTMLDivElement>(null);
  const ownCaret = useRef<HTMLSpanElement>(null);
  const composing = useRef(false);
  const plain = useRef<boolean | null>(null);

  useImperativeHandle(handle, () => ({
    focus: () => root.current?.focus(),
    element: () => root.current,
    caret: () => {
      const element = root.current;
      return element && document.activeElement === element ? (caretOf(element)?.[1] ?? null) : null;
    },
    placeCaret: (at: number) => {
      const element = root.current;
      if (!element) return;
      element.focus({ preventScroll: true });
      setCaret(element, [at, at]);
      // In view in the box it scrolls in, as a textarea keeps its caret: WebKit's focus drops a scrolled box back to its
      // top, preventScroll or not, with the caret far below.
      const holder = element.parentElement?.closest<HTMLElement>("[data-scroll]");
      const selection = document.getSelection();
      if (!holder || !selection?.rangeCount) return;
      const caret =
        selection.getRangeAt(0).getClientRects()[0] ?? selection.getRangeAt(0).getBoundingClientRect();
      const box = holder.getBoundingClientRect();
      // The field's foot, and under the caret what's left of its line and the border, so a caret on the last line
      // lands the box exactly at its end.
      const style = getComputedStyle(element);
      const px = (value: string) => Number.parseFloat(value) || 0;
      const leading = caret.height ? Math.max(0, px(style.lineHeight) - caret.height) / 2 : 0;
      const room = px(style.paddingBottom) + px(style.borderBottomWidth) + leading;
      if (caret.bottom + room > box.bottom) holder.scrollTop += caret.bottom + room - box.bottom;
      else if (caret.top < box.top) holder.scrollTop -= box.top - caret.top;
    },
  }));

  const measure = useCallback(() => {
    const element = root.current;
    if (!element || !onLayout) return;
    const box = element.getBoundingClientRect();
    const rects = new Map<string, Rect[]>();
    for (const span of element.querySelectorAll<HTMLSpanElement>("span[data-mk]")) {
      const range = document.createRange();
      range.selectNodeContents(span);
      const lines: Rect[] = [];
      for (const line of range.getClientRects?.() ?? []) {
        if (line.width === 0) continue;
        lines.push({
          left: line.left - box.left,
          top: line.top - box.top,
          width: line.width,
          height: line.height,
        });
      }
      rects.set(span.dataset.mk as string, lines);
    }
    onLayout(rects);
  }, [onLayout]);

  // Bring the DOM in line with the text and its marks, keeping the caret where it was. Typing that
  // doesn't touch a marked phrase leaves the DOM alone, so the browser's own undo keeps working.
  useLayoutEffect(() => {
    const element = root.current;
    if (!element || composing.current) return;
    if (!canonical(element, value, spans)) {
      const focused = document.activeElement === element;
      const caret = focused ? caretOf(element) : null;
      render(element, value, spans);
      if (caret) setCaret(element, caret);
    }
    element.dataset.empty = String(value === "");
  });

  // Lines open and close by an attribute only: the text isn't touched.
  useLayoutEffect(() => {
    const element = root.current;
    if (!element) return;
    for (const span of element.querySelectorAll<HTMLSpanElement>("span[data-mk]")) {
      const move = spans.find((item) => item.id === span.dataset.mk)?.move;
      if (move && span.dataset.move !== move) span.dataset.move = move;
      const wanted = open.has(span.dataset.mk as string);
      if (wanted && span.dataset.open !== "true") {
        // Starts closed, then opens, so it eases rather than jumps.
        span.dataset.open = "false";
        requestAnimationFrame(() => {
          span.dataset.open = "true";
        });
      } else if (!wanted && span.dataset.open === "true") span.dataset.open = "false";
    }
  });

  // Follow the text as it reflows, and while lines ease open.
  useLayoutEffect(() => {
    measure();
    let frame = 0;
    const until = performance.now() + 450;
    const follow = () => {
      measure();
      if (performance.now() < until) frame = requestAnimationFrame(follow);
    };
    frame = requestAnimationFrame(follow);
    return () => cancelAnimationFrame(frame);
  });

  useLayoutEffect(() => {
    const element = root.current;
    if (!element || typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(() => measure());
    observer.observe(element);
    document.fonts?.ready.then(() => measure()).catch(() => undefined);
    return () => observer.disconnect();
  }, [measure]);

  // On a line opened for a note, where the browser would draw a caret as tall as the line and its note's room, the
  // field draws its own, as tall as an ordinary line, where the words are (Josef, 2026-12-08). The words stay inline.
  useLayoutEffect(() => {
    const element = root.current;
    const caret = ownCaret.current;
    if (!element || !caret || !tallCaret()) return;
    const place = () => {
      let at: DOMRect | null = null;
      const selection = window.getSelection();
      if (document.activeElement === element && selection?.rangeCount && selection.isCollapsed) {
        const here = selection.getRangeAt(0).getClientRects()[0];
        const opened = [...element.querySelectorAll<HTMLSpanElement>('span[data-open="true"]')].some(
          (span) => {
            const range = document.createRange();
            range.selectNodeContents(span);
            const line = range.getClientRects()[0];
            return here && line && Math.abs(line.bottom - here.bottom) < 3;
          },
        );
        const box = (element.parentElement ?? element).getBoundingClientRect();
        if (here?.height && opened && here.top >= box.top && here.bottom <= box.bottom) at = here;
      }
      if (!at) {
        caret.hidden = true;
        delete element.dataset.ownCaret;
        return;
      }
      const line = Number.parseFloat(getComputedStyle(element).lineHeight) || at.height;
      const holder = (caret.offsetParent as HTMLElement | null) ?? element;
      const parent = holder.getBoundingClientRect();
      caret.style.left = `${at.left - parent.left - 1}px`;
      // In the box's own coordinates, which scroll with the words.
      caret.style.top = `${at.top + at.height / 2 - line / 2 - parent.top + holder.scrollTop}px`;
      caret.style.height = `${line}px`;
      caret.hidden = false;
      element.dataset.ownCaret = "true";
      // Solid again each time it moves, as the browser's own is.
      for (const blink of caret.getAnimations?.() ?? []) blink.currentTime = 0;
    };
    const events = ["selectionchange", "focusin", "focusout"] as const;
    for (const name of events) document.addEventListener(name, place);
    element.addEventListener("transitionend", place);
    const scroller = element.parentElement;
    scroller?.addEventListener("scroll", place);
    window.addEventListener("resize", place);
    return () => {
      for (const name of events) document.removeEventListener(name, place);
      element.removeEventListener("transitionend", place);
      scroller?.removeEventListener("scroll", place);
      window.removeEventListener("resize", place);
    };
  }, []);

  useLayoutEffect(() => {
    const element = root.current;
    if (!element) return;
    plain.current ??= supportsPlainText();
    element.contentEditable = readOnly ? "false" : plain.current ? "plaintext-only" : "true";
  }, [readOnly]);

  const emit = () => {
    const element = root.current;
    if (element) onChange(textOf(element));
  };

  const paste = (event: ClipboardEvent<HTMLDivElement>) => {
    // Only words come in: no formatting, links or pictures.
    event.preventDefault();
    const text = event.clipboardData.getData("text/plain").replace(/\r\n?/g, "\n");
    if (!text) return;
    onPaste?.(text);
    insert(text);
  };

  const insert = (text: string) => {
    // insertText keeps the browser's undo. Where it isn't there, put the words in by hand.
    if (document.execCommand?.("insertText", false, text)) return;
    const element = root.current;
    if (!element) return;
    const caret = caretOf(element) ?? [value.length, value.length];
    onChange(value.slice(0, caret[0]) + text + value.slice(caret[1]));
  };

  return (
    <>
      {/* biome-ignore lint/a11y/useSemanticElements: a textarea can't open one line for a note */}
      <div
        id={id}
        ref={root}
        role="textbox"
        tabIndex={0}
        aria-multiline="true"
        aria-labelledby={labelledBy}
        aria-invalid={invalid || undefined}
        aria-readonly={readOnly || undefined}
        aria-placeholder={placeholder}
        data-placeholder={placeholder}
        className="lib-field"
        spellCheck
        suppressContentEditableWarning
        onInput={() => {
          if (!composing.current) emit();
        }}
        onCompositionStart={() => {
          composing.current = true;
        }}
        onCompositionEnd={() => {
          composing.current = false;
          emit();
        }}
        onPaste={paste}
        // A line that has finished opening has moved the words after it: draw the ink where they are now.
        onTransitionEnd={measure}
        onKeyDown={(event) => {
          onKeyDown?.(event);
          if (event.defaultPrevented) return;
          // Without plain-text editing a browser may write a new line as a block; write a plain one.
          if (event.key === "Enter" && !plain.current && !event.metaKey && !event.ctrlKey) {
            event.preventDefault();
            insert("\n");
          }
        }}
      />
      <span className="lib-caret" ref={ownCaret} hidden aria-hidden="true" />
    </>
  );
}
