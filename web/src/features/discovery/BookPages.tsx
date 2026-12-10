import { type ReactNode, useLayoutEffect, useMemo, useRef } from "react";
import { ArtImage } from "../../ui/art/ArtImage";
import "./BookPages.css";

// The parts of an open book's pages (canvas page "The book", boards AuthorPage3, BookStates and MyBookEdit; approved by
// Josef 2026-12-09; docs/design/system.md, "Build handoff: the book, reading and editing"). The desktop reader, the
// phone reader and My book all set their pages from these, so a reader's book and your own read the same.

/** The author's CWRU line, printed as it comes ("Computer Science · 2027"), with nothing before it for anyone (Josef,
 *  2026-12-09, board CwruMark), so `verified` goes unread. */
export interface CwruLine {
  line: string;
  verified: boolean;
}

/** A name longer than this steps down a size and wraps. */
const LONG_NAME = 22;

/** The sun: a halftone disc in the book's colour, about 700px across, its centre 170px below the plate, so only a low,
 *  wide arc shows. Dots on a 7px grid (every other row offset half a step) grow from nothing to 2.1px toward its heart.
 *  Drawn once for a strip wider than any plate and centred, so every width shows the same arc. */
const SUN = { width: 800, height: 180, below: 170, step: 7, largest: 2.1, edge: [250, 350] as const };

function smooth(from: number, to: number, at: number) {
  const t = Math.min(1, Math.max(0, (at - from) / (to - from)));
  return t * t * (3 - 2 * t);
}

function sunPath(): string {
  const { width, height, below, step, largest, edge } = SUN;
  const centre = { x: width / 2, y: height + below };
  let d = "";
  for (let row = 0, y = step / 2; y < height; row++, y += step) {
    for (let x = (row % 2) * (step / 2) + step / 2; x < width; x += step) {
      const r = largest * (1 - smooth(edge[0], edge[1], Math.hypot(x - centre.x, y - centre.y)));
      if (r < 0.35) continue;
      // A dot as two half-circle arcs.
      const a = r.toFixed(2);
      d += `M${(x - r).toFixed(2)} ${y.toFixed(2)}a${a} ${a} 0 1 0 ${(2 * r).toFixed(2)} 0a${a} ${a} 0 1 0 ${(-2 * r).toFixed(2)} 0`;
    }
  }
  return d;
}
let sun: string | null = null;

/** The sun, under the plate's words (or, on a phone, across the page's foot). One colour: the book's (--book-sun). */
export function Sun() {
  sun ??= sunPath();
  return (
    <svg
      className="bp-sun"
      width={SUN.width}
      height={SUN.height}
      viewBox={`0 0 ${SUN.width} ${SUN.height}`}
      aria-hidden="true"
      focusable="false"
    >
      <path d={sun} />
    </svg>
  );
}

/** The author's bookplate: The author, the name, the CWRU line, the summary and what to ask them about. What's missing
 *  is left out and the plate closes up. `children` replaces the words (the summary and topics), for My book's fields.
 *  `state` (opening, failed, gone) is said in the plate in place of the author. */
export function AuthorPlate({
  author,
  cwru,
  summary,
  topics,
  state,
  children,
  withSun = true,
}: {
  author: string;
  cwru?: CwruLine | null;
  summary?: string | null;
  topics?: readonly string[];
  state?: ReactNode;
  children?: ReactNode;
  withSun?: boolean;
}) {
  if (state) return <div className="bp-plate bp-plate-state">{state}</div>;
  return (
    <div className="bp-plate">
      {withSun && <Sun />}
      <p className="bp-of">The author</p>
      <h2 className={author.length > LONG_NAME ? "bp-name bp-name-long" : "bp-name"}>{author}</h2>
      {cwru?.line && <p className="bp-cwru">{cwru.line}</p>}
      {children ?? (
        <>
          {summary && <p className="bp-summary">{summary}</p>}
          {topics && topics.length > 0 && <Topics topics={topics} />}
        </>
      )}
    </div>
  );
}

/** Ask me about, and the topics as chips. Chips are words, not buttons. */
export function Topics({ topics, children }: { topics: readonly string[]; children?: ReactNode }) {
  return (
    <div className="bp-ask">
      <h3>Ask me about</h3>
      {children ?? (
        <ul className="bp-chips">
          {topics.map((topic) => (
            <li key={topic}>{topic}</li>
          ))}
        </ul>
      )}
    </div>
  );
}

export interface ContentsChapter {
  id: string;
  title: string;
}

/** The contents, set like a printed contents page: each title wraps freely and a dot leader runs along its last line,
 *  from 8px after its last word to the number, with nothing behind the words (the page's scene shows through its dot
 *  screen, Scene's `whole`). No summaries: chapters have none (Josef, 2026-12-10). A line is one target, from the
 *  title to the number. `current` marks the chapter being read (the left page beside a chapter): it stays in ink with
 *  a filled dot in the margin, and the others go grey. */
/** The leader starts this far after a title's last word. */
const LEADER_GAP = 8;

export function Contents({
  chapters,
  current,
  onOpen,
}: {
  chapters: readonly ContentsChapter[];
  current?: number;
  onOpen: (chapter: number) => void;
}) {
  const beside = current !== undefined;
  const list = useRef<HTMLOListElement>(null);
  // Where each leader starts: its title's last line box, measured, as CSS can't reach it. Again whenever the list's
  // width changes (fonts arriving, a resize), before paint so a leader never shows under a word.
  // biome-ignore lint/correctness/useExhaustiveDependencies: new chapters are new titles, so the leaders are measured again
  useLayoutEffect(() => {
    const element = list.current;
    if (!element) return;
    const place = () => {
      for (const line of element.querySelectorAll<HTMLElement>(".bp-tl")) {
        const lines = line.querySelector("strong")?.getClientRects();
        const last = lines?.[lines.length - 1];
        if (!last) continue;
        const scale = line.offsetWidth ? line.getBoundingClientRect().width / line.offsetWidth : 1;
        const left = (last.right - line.getBoundingClientRect().left) / (scale || 1) + LEADER_GAP;
        line.style.setProperty("--leader-from", `${Math.round(left)}px`);
      }
    };
    place();
    const watch = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(place);
    watch?.observe(element);
    void document.fonts?.ready.then(place);
    return () => watch?.disconnect();
  }, [chapters]);
  return (
    <ol ref={list} className={beside ? "bp-toc bp-toc-beside" : "bp-toc"}>
      {chapters.map((chapter, index) => {
        const here = current === index + 1;
        return (
          <li key={chapter.id} aria-current={here ? "page" : undefined}>
            <button type="button" aria-label={chapter.title} onClick={() => onOpen(index + 1)}>
              <span className="bp-tl">
                <strong>{chapter.title}</strong>
                <b aria-hidden="true">{index + 1}</b>
              </span>
            </button>
          </li>
        );
      })}
    </ol>
  );
}

/** A chapter's words: paragraphs indented, not spaced, as its author broke them. */
export function ChapterText({ text }: { text: string }) {
  const paragraphs = useMemo(
    () =>
      text
        .split(/\n+/)
        .map((paragraph) => paragraph.trim())
        .filter(Boolean),
    [text],
  );
  return (
    <div className="bp-text">
      {paragraphs.map((paragraph, index) => (
        // biome-ignore lint/suspicious/noArrayIndexKey: paragraphs have no ids, and their order is the text's
        <p key={index}>{paragraph}</p>
      ))}
    </div>
  );
}

/** The book's scene at the foot of a page, always below the words: it takes the room left under them, and with less
 *  than 90px left there is none (a size container query, BookPages.css), so no page has to measure itself. `sync` for
 *  a copy on a turning leaf, which mounts mid-turn and must not paint blank for a frame (ArtImage).
 *  `whole`, the contents page's (board ContentsScene, Josef 2026-12-10): the whole painting fills the page behind the
 *  words, unmasked, and the contents sit on a screen of paper dots from the page's top to 90px under their last line. */
export function Scene({ src, sync, whole }: { src: string; sync?: boolean; whole?: boolean }) {
  const screen = useRef<HTMLElement>(null);
  // The screen's length: to the contents' last line, measured in the page (its parent), as the list changes.
  useLayoutEffect(() => {
    const element = screen.current;
    const page = element?.parentElement;
    if (!element || !page) return;
    const reach = () => {
      const rows = page.querySelectorAll(".bp-toc > li");
      const last = rows[rows.length - 1];
      const box = page.getBoundingClientRect();
      const scale = page.offsetHeight ? box.height / page.offsetHeight : 1;
      const end = last ? (last.getBoundingClientRect().bottom - box.top) / (scale || 1) : 0;
      element.style.setProperty("--contents-end", `${Math.round(end)}px`);
    };
    reach();
    const watch = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(reach);
    watch?.observe(page);
    const words = page.querySelector(".bp-toc");
    if (words) watch?.observe(words);
    void document.fonts?.ready.then(reach);
    return () => watch?.disconnect();
  }, []);
  return (
    <>
      <div className="bp-scene" data-whole={whole || undefined} aria-hidden="true">
        <ArtImage className="bp-scene-art" src={src} sync={sync} />
      </div>
      {whole && <i ref={screen} className="bp-screen" aria-hidden="true" />}
    </>
  );
}

/** An unclaimed book's sources on one line: "Sources: Weatherhead News, 2019 · Personal blog, 2020", each name a link
 * where it has one (Josef, 2026-12-09). */
export function SourceNote({
  sources,
}: {
  sources: readonly { name: string; url?: string | null; year?: number | null }[];
}) {
  return (
    <p className="bp-source">
      {sources.length > 1 ? "Sources: " : "Source: "}
      {sources.map((source, index) => (
        <span key={`${source.name}-${source.year ?? ""}`}>
          {index > 0 && " \u00b7 "}
          {source.url ? (
            <a href={source.url} target="_blank" rel="noreferrer">
              {source.name}
            </a>
          ) : (
            source.name
          )}
          {source.year ? `, ${source.year}` : ""}
        </span>
      ))}
    </p>
  );
}
