import {
  type KeyboardEvent,
  type Ref,
  useCallback,
  useImperativeHandle,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import type { InterviewClient, LibrarianView } from "../interviewClient";
import { AnswerText, type AnswerTextHandle, type Rect } from "./AnswerText";
import { Hand } from "./Hand";
import { Ink } from "./Ink";
import { type Reaction, useLibrarian } from "./useLibrarian";
import "./Librarian.css";

// The answer field with the Librarian reading over the member's shoulder: the member's words, the
// marks on them, and a line of its own when there's something to say there.

/** The line of its own sits this far under the words (or under the placeholder in an empty box)... */
const UNDER_WORDS = 14;
/** ...and keeps at least this clear of the box's foot. */
const ABOVE_FOOT = 12;

type MarginPlace = { top: number; left: number; width: number } | "below";

export interface LibrarianContext {
  client: InterviewClient;
  interviewId: string;
  questionId: string;
  view: LibrarianView | null | undefined;
  say: (line: string) => void;
  react?: (reaction: Reaction) => void;
}

export interface LibrarianFieldHandle {
  focus(): void;
  /** True when Send should hold, because the Librarian has just said something it must see first. */
  holdSend(text: string): boolean;
}

interface Props {
  id: string;
  labelId: string;
  value: string;
  placeholder?: string;
  invalid?: boolean;
  onChange: (text: string) => void;
  onKeyDown?: (event: KeyboardEvent<HTMLDivElement>) => void;
  librarian: LibrarianContext;
  handle?: Ref<LibrarianFieldHandle>;
}

// Notes need room above their words.
const OPENS = new Set(["underline", "strike", "note", "highlight"]);

export function LibrarianField({
  id,
  labelId,
  value,
  placeholder,
  invalid,
  onChange,
  onKeyDown,
  librarian,
  handle,
}: Props) {
  const text = useRef<AnswerTextHandle>(null);
  const [rects, setRects] = useState(new Map<string, Rect[]>());
  const lastLayout = useRef("");
  const { marks, placed, margin, pasted, holdForContact } = useLibrarian({ ...librarian, text: value });
  const box = useRef<HTMLDivElement>(null);
  const line = useRef<HTMLParagraphElement>(null);
  const [marginAt, setMarginAt] = useState<MarginPlace | null>(null);

  // The Librarian writes its own line inside the box as it is, just under the words, or under the placeholder when
  // the box is empty: never at the box's foot, and never making the box taller (Josef, 2026-12-08). Only a box whose
  // words already run to its foot gives the line room of its own below them.
  const marginId = margin?.id;
  useLayoutEffect(() => {
    if (!marginId) {
      setMarginAt(null);
      return;
    }
    const holder = box.current;
    const field = holder?.querySelector<HTMLElement>(".lib-field");
    const note = line.current;
    if (!holder || !field || !note) return;
    const place = () => {
      const style = getComputedStyle(field);
      const padTop = Number.parseFloat(style.paddingTop) || 0;
      const padLeft = Number.parseFloat(style.paddingLeft) || 0;
      const lineHeight = Number.parseFloat(style.lineHeight) || Number.parseFloat(style.fontSize) * 1.6 || 30;
      const top = holder.getBoundingClientRect().top;
      let wordsEnd = field.offsetTop + padTop + lineHeight;
      // Without layout (a test's DOM) there are no words to measure: the line goes under the first.
      if (value.trim() && typeof Range.prototype.getBoundingClientRect === "function") {
        const range = document.createRange();
        range.selectNodeContents(field);
        const words = range.getBoundingClientRect();
        if (words.height) wordsEnd = words.bottom - top;
      }
      const at = wordsEnd + UNDER_WORDS;
      const room = field.offsetTop + field.offsetHeight - ABOVE_FOOT - note.offsetHeight;
      setMarginAt(
        at <= room
          ? { top: at, left: field.offsetLeft + padLeft, width: field.clientWidth - 2 * padLeft }
          : "below",
      );
    };
    place();
    const watch = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(place);
    watch?.observe(field);
    return () => watch?.disconnect();
  }, [marginId, value]);

  useImperativeHandle(handle, () => ({
    focus: () => text.current?.focus(),
    holdSend: holdForContact,
  }));

  const spans = useMemo(
    () =>
      placed.map((p) => ({
        id: p.item.id,
        start: p.start,
        end: p.end,
        move: p.item.move,
      })),
    [placed],
  );
  const open = useMemo(() => {
    const lines = new Set<string>();
    for (const shown of marks) if (shown.mark.note && OPENS.has(shown.mark.move)) lines.add(shown.mark.id);
    return lines;
  }, [marks]);

  const onLayout = useCallback((next: Map<string, Rect[]>) => {
    const key = JSON.stringify(
      [...next].map(([key, lines]) => [key, lines.map((r) => [r.left, r.top, r.width].map(Math.round))]),
    );
    if (key === lastLayout.current) return;
    lastLayout.current = key;
    setRects(next);
  }, []);

  return (
    <div className="lib-box" ref={box}>
      <AnswerText
        id={id}
        labelledBy={labelId}
        value={value}
        placeholder={placeholder}
        spans={spans}
        open={open}
        invalid={invalid}
        onChange={onChange}
        onPaste={pasted}
        onKeyDown={onKeyDown}
        onLayout={onLayout}
        handle={text}
      />
      <Ink marks={marks} rects={rects} />
      {margin && (
        <p
          ref={line}
          className="lib-margin"
          data-at={marginAt === "below" ? "below" : marginAt ? "in" : "measuring"}
          style={
            marginAt && marginAt !== "below"
              ? { top: marginAt.top, left: marginAt.left, width: marginAt.width }
              : undefined
          }
          aria-hidden="true"
        >
          <Hand text={margin.text} life={margin.life} />
        </p>
      )}
    </div>
  );
}
