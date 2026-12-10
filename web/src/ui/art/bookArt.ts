import type { CSSProperties } from "react";
import { markArrived } from "./ArtImage";
import watercolor from "./watercolor/manifest.json";

// Book art: watercolor set 3, 40 arts approved by Josef (docs/design/art/watercolor/set-3/README.md, 2026-12-07). It
// replaced strata and watercolor set 1, so a book's design is "watercolor/<key>". A book's art is chosen from its id
// out of every art, so each art is equally likely, the same book has the same art on every screen and after every
// reload, and its cover and its opened title page always match. On My book the author can choose another design; the
// book then carries it (`design`), and every screen uses that instead.

const covers = import.meta.glob<string>("./watercolor/covers/*.webp", {
  eager: true,
  query: "?url",
  import: "default",
});
// The shelf-size copy of each cover (352 px wide, the shelf book at 2x; web/scripts/shelf-covers.sh), for the rows of
// books on the shelf, where most covers are seen and the full cover would be about two-fifths more to download.
const shelfCovers = import.meta.glob<string>("./watercolor/covers/shelf/*.webp", {
  eager: true,
  query: "?url",
  import: "default",
});
const pages = import.meta.glob<string>("./watercolor/pages/*.webp", {
  eager: true,
  query: "?url",
  import: "default",
});

// The quick paint-in clip of each cover (about 4 seconds, 472x688 like the cover; Josef, 2026-11-23), played once when a
// member's book first lands on the shelf. Its first frame is the white cover and its last is the cover itself.
// URLs only: a clip is downloaded when a <video> asks for it. An art with no clip has null, and its cover shows the
// still.
const clips = import.meta.glob<string>(["./watercolor/anim/*-quick.webm", "./watercolor/anim/*-quick.mp4"], {
  eager: true,
  query: "?url",
  import: "default",
});

// The slow loop of each watercolour (25 s, seamless: it paints in, rests, washes back to paper), for the blank book
// on the signed-out pages only (Josef, 2026-11-23). URLs only, like the quick clips.
const loops = import.meta.glob<string>(["./watercolor/anim/*-loop.webm", "./watercolor/anim/*-loop.mp4"], {
  eager: true,
  query: "?url",
  import: "default",
});

export type BookArt = {
  /** "watercolor/<key>", as a book stores its design. */
  id: string;
  key: string;
  name: string;
  /** The colour of the title and name on this cover: art data, not a UI colour. */
  ink: string;
  /** The colour of the opened book's title, which sits on paper. */
  pageInk: string;
  /** The dot halo's colour behind the book at the reveal and in the Design studio, sampled from the cover. */
  halo: string;
  /** The ground a blended author name sits on (ui/art/nameLabel.ts): the art's own colour where its ink reads best. */
  nameGround: string;
  cover: string;
  /** The cover at shelf size, or the full cover where there is no shelf copy. */
  shelfCover: string;
  page: string;
  /** The cover painting itself in, as WebM and MP4 (the browser picks one). Null if this art has no clip yet. */
  anim: { webm: string; mp4: string } | null;
  /** The slow sign-in loop. Null if this art has none yet. */
  loop: { webm: string; mp4: string } | null;
};

function clip(found: Record<string, string>, key: string, kind: "quick" | "loop") {
  const webm = found[`./watercolor/anim/${key}-${kind}.webm`];
  const mp4 = found[`./watercolor/anim/${key}-${kind}.mp4`];
  return webm && mp4 ? { webm, mp4 } : null;
}

/** Every art, in a fixed order: a book's art depends on it, so new arts go on the end. */
export const BOOK_ARTS: BookArt[] = watercolor.arts.map((art) => ({
  id: `watercolor/${art.key}`,
  key: art.key,
  name: art.name,
  ink: art.coverInk,
  pageInk: art.pageInk,
  halo: art.halo,
  nameGround: art.nameGround,
  cover: covers[`./watercolor/${art.cover}`] ?? "",
  shelfCover:
    shelfCovers[`./watercolor/${art.cover.replace("covers/", "covers/shelf/")}`] ??
    covers[`./watercolor/${art.cover}`] ??
    "",
  page: pages[`./watercolor/${art.page}`] ?? "",
  anim: clip(clips, art.key, "quick"),
  loop: clip(loops, art.key, "loop"),
}));

/** The book's art: the design its author chose (an art's id, "<kind>/<key>"), or else a stable hash of its id
 *  (FNV-1a) modulo every art, so books with no choice keep the art they always had. */
export function artFor(bookId: string, design?: string | null): BookArt {
  const chosen = design ? BOOK_ARTS.find((art) => art.id === design) : undefined;
  if (chosen) return chosen;
  let hash = 0x811c9dc5;
  for (let index = 0; index < bookId.length; index++) {
    hash ^= bookId.charCodeAt(index);
    hash = Math.imul(hash, 0x01000193);
  }
  return BOOK_ARTS[(hash >>> 0) % BOOK_ARTS.length] as BookArt;
}

/** Put on a `.book-cover`: its type takes the art's ink, and the name sits on the paint with no knockout, unless it
 *  blends in there (ArtImage then labels it in --art-ground: ui/art/nameLabel.ts). */
export function coverInk(art: BookArt): CSSProperties {
  return {
    "--art-ink": art.ink,
    "--art-knockout": "transparent",
    "--art-ground": art.nameGround,
  } as CSSProperties;
}

/** Put on the opened book's title page. */
export function pageInk(art: BookArt): CSSProperties {
  // --book-sun: the book's one colour for the sun on its author plate (BookPages.tsx), the halo's, taken from its art.
  return { "--page-ink": art.pageInk, "--book-sun": art.halo } as CSSProperties;
}

/** Any art but the ones given, at random: the reveal's first cover, and the studio's Shuffle. */
export function randomArt(not: string[] = []): BookArt {
  const pool = BOOK_ARTS.filter((art) => !not.includes(art.id));
  const from = pool.length ? pool : BOOK_ARTS;
  return from[Math.floor(Math.random() * from.length)] as BookArt;
}

const decoded = new Set<string>();
const decoding = new Map<string, Promise<void>>();
// The decoded images themselves, held for the visit: a bitmap nothing refers to can be dropped from the browser's
// decoded-image cache, and the first page turn then decodes it again mid-animation.
const kept = new Set<HTMLImageElement>();

/** Fetches and decodes both of a book's pictures, once; it settles even if one fails, so nothing waits for ever. */
export function loadArt(art: BookArt): Promise<void> {
  const earlier = decoding.get(art.id);
  if (earlier) return earlier;
  const decode = (src: string) => {
    if (typeof Image === "undefined" || !src) return Promise.resolve();
    const image = new Image();
    image.src = src;
    kept.add(image);
    const decoded = typeof image.decode === "function" ? image.decode() : Promise.resolve();
    return decoded.then(
      () => markArrived(src),
      () => undefined,
    );
  };
  const done = Promise.all([decode(art.cover), decode(art.page)]).then(() => {
    decoded.add(art.id);
  });
  decoding.set(art.id, done);
  return done;
}

/** Whether a book's pictures are already decoded, so it can open at once. */
export function artReady(art: BookArt): boolean {
  return decoded.has(art.id);
}
