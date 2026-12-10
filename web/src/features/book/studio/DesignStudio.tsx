import { useEffect, useRef, useState } from "react";
import { ArtImage } from "../../../ui/art/ArtImage";
import { BOOK_ARTS, type BookArt, coverInk, randomArt } from "../../../ui/art/bookArt";
import { Button } from "../../../ui/Button";
import { Floor } from "../../../ui/Floor";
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
  useEffect(() => {
    heading.current?.focus({ preventScroll: true });
  }, []);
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
      {/* Never scrolled for the member: it opens at the top and stays where they leave it (Josef, 2026-12-10). */}
      <div className="ds-scroll">
        <ul className="ds-grid">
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
