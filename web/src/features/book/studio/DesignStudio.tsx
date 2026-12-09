import { useEffect, useRef, useState } from "react";
import { ArtImage } from "../../../ui/art/ArtImage";
import { BOOK_ARTS, type BookArt, coverInk, randomArt } from "../../../ui/art/bookArt";
import { Button } from "../../../ui/Button";
import { Floor } from "../../../ui/Floor";
import { reducedMotion } from "../../interview/librarian/pen";
import { Book3D } from "./Book3D";
import "./DesignStudio.css";
import { CoverTitle } from "../../../ui/CoverTitle";

// The Design studio (StartStudio, approved by Josef 2026-12-07): one studio, opened from the reveal (Edit design) and
// from My book (the pen). The book stands on the floor of dots in its cover's colour; beside it every watercolour design, each as the member's own
// cover, the one being tried at full colour and stepped forward. Nothing is kept until Use this design.

function Cover({ art, title, author }: { art: BookArt; title: string; author: string }) {
  return (
    <span className="book">
      <span className="book-cover" style={coverInk(art)}>
        <ArtImage className="book-art" src={art.cover} />
        <CoverTitle title={title} />
        <span className="book-author">{author}</span>
      </span>
    </span>
  );
}

function ShuffleIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <rect x="3.5" y="3.5" width="17" height="17" rx="3" stroke="currentColor" strokeWidth="2.2" />
      <circle cx="8.5" cy="8.5" r="1.6" fill="currentColor" />
      <circle cx="15.5" cy="15.5" r="1.6" fill="currentColor" />
      <circle cx="12" cy="12" r="1.6" fill="currentColor" />
    </svg>
  );
}

/** The studio's side: the designs, Shuffle, and the way back. */
export function StudioPanel({
  trying,
  title,
  author,
  busy = false,
  error = null,
  backLabel,
  onTry,
  onUse,
  onBack,
}: {
  /** The design the book is wearing now. */
  trying: BookArt;
  title: string;
  author: string;
  busy?: boolean;
  error?: string | null;
  backLabel: string;
  onTry: (art: BookArt) => void;
  onUse: () => void;
  onBack: () => void;
}) {
  const heading = useRef<HTMLHeadingElement>(null);
  const grid = useRef<HTMLUListElement>(null);
  useEffect(() => {
    heading.current?.focus({ preventScroll: true });
  }, []);
  // The design being tried sits in the middle of the grid: at once on opening, and eased there after Shuffle. Only the
  // grid scrolls, never the page around it (QC 2026-12-07: scrollIntoView panned the whole page on a phone).
  const opened = useRef(false);
  // biome-ignore lint/correctness/useExhaustiveDependencies: follows the design being tried
  useEffect(() => {
    const scroller = grid.current?.parentElement;
    const option = grid.current?.querySelector<HTMLElement>('[aria-pressed="true"]');
    if (!scroller || !option) return;
    // Offsets, not client rects: in iOS Safari the rects of zoomed covers don't match the scroll coordinates, and
    // the strip opened a screen off-centre (QC 2026-12-07). The scroller is the options' offset parent.
    scroller.scrollTo?.({
      top: option.offsetTop - (scroller.clientHeight - option.offsetHeight) / 2,
      left: option.offsetLeft - (scroller.clientWidth - option.offsetWidth) / 2,
      behavior: opened.current && !reducedMotion() ? "smooth" : "auto",
    });
    opened.current = true;
  }, [trying.id]);
  return (
    <section className="ds-panel" aria-labelledby="ds-title">
      <div className="ds-head">
        <h2 id="ds-title" ref={heading} tabIndex={-1}>
          Design studio
        </h2>
        <button type="button" className="ds-shuffle" onClick={() => onTry(randomArt([trying.id]))}>
          <ShuffleIcon />
          Shuffle
        </button>
      </div>
      <div className="ds-scroll">
        <ul className="ds-grid" ref={grid}>
          {BOOK_ARTS.map((art) => (
            <li key={art.id}>
              <button
                type="button"
                className="ds-opt"
                aria-label={art.name}
                aria-pressed={art.id === trying.id}
                onClick={() => art.id !== trying.id && onTry(art)}
              >
                <Cover art={art} title={title} author={author} />
              </button>
            </li>
          ))}
        </ul>
      </div>
      {error && (
        <p className="message message-error" role="alert">
          <span>!</span>
          <span>{error}</span>
        </p>
      )}
      <div className="ds-go">
        <Button onClick={onUse} aria-busy={busy || undefined} disabled={busy}>
          Use this design
        </Button>
        <button type="button" className="button button-quiet" onClick={onBack}>
          {backLabel}
        </button>
      </div>
    </section>
  );
}

/** The studio on its own page, from My book's pen: the book on the floor beside the panel. Trying a design recolours
 *  the floor. Use this design changes the cover on the shelf at once. */
export function DesignStudio({
  current,
  title,
  author,
  busy,
  error,
  onUse,
  onBack,
}: {
  current: BookArt;
  title: string;
  author: string;
  busy: boolean;
  error: string | null;
  onUse: (art: BookArt) => void;
  onBack: () => void;
}) {
  const [trying, setTrying] = useState(current);
  return (
    <div className="ds-studio ds-own">
      <Floor halo={trying.halo} />
      <div className="ds-stage">
        <Book3D art={trying} title={title} author={author} place="studio" />
      </div>
      <StudioPanel
        trying={trying}
        title={title}
        author={author}
        busy={busy}
        error={error}
        backLabel="Back to my book"
        onTry={setTrying}
        onUse={() => onUse(trying)}
        onBack={onBack}
      />
    </div>
  );
}
