import { type ReactNode, useMemo } from "react";
import { ArtImage } from "../../ui/art/ArtImage";
import "./BookPages.css";

// The parts of an open book's pages (canvas page "The book", boards AuthorPage3, BookStates and MyBookEdit; approved by
// Josef 2026-12-09; docs/design/system.md, "Build handoff: the book, reading and editing"). The desktop reader, the
// phone reader and My book all set their pages from these, so a reader's book and your own read the same.

/** The author's CWRU line, printed as it comes ("Computer Science · 2027"), with a tick when verified. */
export interface CwruLine {
  line: string;
  verified: boolean;
}

/** Past this many chapters the contents drop their one-line summaries. */
export const SUMMARIES_UP_TO = 5;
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

function Tick() {
  return (
    <svg className="bp-tick" viewBox="0 0 13 13" aria-hidden="true" focusable="false">
      <circle cx="6.5" cy="6.5" r="6.5" />
      <path d="M3.6 6.7 5.7 8.7 9.5 4.5" />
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
      {cwru?.line && (
        <p className="bp-cwru">
          {cwru.verified && <Tick />}
          <span>{cwru.line}</span>
        </p>
      )}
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
  contents_line?: string | null;
}

/** The contents, set like a printed contents page: each title wraps freely, a dot leader runs along its last line to
 *  the number, and under it the chapter's one-line summary (none past five chapters). A line is one target, from the
 *  title to the number. `current` marks the chapter being read (the left page beside a chapter): it stays in ink with
 *  its summary and a filled dot in the margin, and the others go grey, titles only. */
export function Contents({
  chapters,
  current,
  onOpen,
}: {
  chapters: readonly ContentsChapter[];
  current?: number;
  onOpen: (chapter: number) => void;
}) {
  const many = chapters.length > SUMMARIES_UP_TO;
  const beside = current !== undefined;
  const className = ["bp-toc", many && "bp-toc-many", beside && "bp-toc-beside"].filter(Boolean).join(" ");
  return (
    <ol className={className}>
      {chapters.map((chapter, index) => {
        const here = current === index + 1;
        const line = !many && (!beside || here) ? chapter.contents_line : null;
        return (
          <li key={chapter.id} aria-current={here ? "page" : undefined}>
            <button type="button" aria-label={chapter.title} onClick={() => onOpen(index + 1)}>
              <span className="bp-tl">
                <strong>{chapter.title}</strong>
                <b aria-hidden="true">{index + 1}</b>
              </span>
              {line && <span className="bp-line">{line}</span>}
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
 *  a copy on a turning leaf, which mounts mid-turn and must not paint blank for a frame (ArtImage). */
export function Scene({ src, sync }: { src: string; sync?: boolean }) {
  return (
    <div className="bp-scene" aria-hidden="true">
      <ArtImage className="bp-scene-art" src={src} sync={sync} />
    </div>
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
