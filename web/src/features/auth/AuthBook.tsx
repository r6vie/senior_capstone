import { type CSSProperties, useEffect, useLayoutEffect, useRef, useState } from "react";
import { ArtImage } from "../../ui/art/ArtImage";
import { artFor, type BookArt } from "../../ui/art/bookArt";
import "../book/studio/Book3D.css";
import { type CoverInks, PaintingCover } from "./PaintingCover";
import type { RequestedBook } from "./RequestedBook";

// The signed-out pages' book (AuthUp, approved by Josef 2026-12-07): the reveal's 3D book, turned to three-quarters,
// bobbing gently, with no shadow. Its cover is the painting book: one watercolour after another paints in and washes
// off, clean, with no dot screen over it, and joining letters the member's name onto it as they type. A visitor asking
// for a book sees that book instead, still. `onColour` tells the page the colour on the cover now, for the floor.

/** Every member's book has the same working title until the Librarian finds theirs. */
const WORKING_TITLE = "What Only You Know";
/** The smallest a long name is set, as a share of its usual size, before it may break mid-word. */
const SMALLEST_NAME = 0.55;

/** A name on the cover breaks only between words: when its longest word is wider than the cover, the whole name is
 *  set smaller to fit it (QC 2026-12-07). */
function useNameFit(name: string | undefined) {
  const ref = useRef<HTMLSpanElement>(null);
  // biome-ignore lint/correctness/useExhaustiveDependencies: a new name is what calls for a fresh measure
  useLayoutEffect(() => {
    const span = ref.current;
    if (!span) return;
    span.style.removeProperty("--fit");
    delete span.dataset.squeezed;
    // The span is as wide as the cover allows; a word wider than that shows as overflow.
    const over = span.scrollWidth / Math.max(span.clientWidth, 1);
    if (over <= 1.01) return;
    const fit = Math.max(SMALLEST_NAME, 1 / over);
    span.style.setProperty("--fit", fit.toFixed(3));
    if (span.scrollWidth > span.clientWidth + 1) span.dataset.squeezed = "";
  }, [name]);
  return ref;
}

export function AuthBook({
  author,
  requested,
  onColour,
}: {
  /** The name on the cover. Empty shows where it will go; leave it out for a book with no name yet. */
  author?: string;
  requested?: RequestedBook | null;
  onColour: (colour: string | null) => void;
}) {
  // How the title and the name are set over the painting: the cover's own ink, or a knockout, over dark paint.
  const [inks, setInks] = useState<CoverInks>({ title: null, knockout: false });
  // The watercolour on the cover now, and the last one, which the spine keeps as it fades.
  const [painted, setPainted] = useState<BookArt | null>(null);
  const [spine, setSpine] = useState<BookArt | null>(null);
  const asked = requested ? artFor(requested.id, requested.design) : null;
  const nameRef = useNameFit(asked ? requested?.author_name : author);
  const spineArt = asked ?? spine;
  // biome-ignore lint/correctness/useExhaustiveDependencies: for each asked-for book
  useEffect(() => {
    if (asked) onColour(asked.halo);
  }, [asked?.id]);
  return (
    <div className="b3 auth-b3" data-painted={Boolean(asked || painted) || undefined} aria-hidden="true">
      <div className="b3-move">
        <div className="b3-float">
          <div className="b3-scene">
            <div className="b3-book">
              <span className="b3-face b3-back" />
              <span className="b3-face b3-top" />
              <span className="b3-face b3-edge" />
              <span className="b3-face b3-spine">
                {/* Always there, so the first painting fades in from nothing as the later ones do. */}
                <span
                  className="b3-spine-art"
                  style={spineArt ? { backgroundImage: `url(${spineArt.cover})` } : undefined}
                />
              </span>
              <div className="b3-face b3-front">
                {asked && requested ? (
                  <span className="auth-cover">
                    <ArtImage className="auth-paint" src={asked.cover} />
                    <span className="auth-booktitle" style={{ color: asked.ink }}>
                      {requested.title}
                    </span>
                    <span className="auth-author" ref={nameRef} style={{ color: asked.ink }}>
                      {requested.author_name}
                    </span>
                  </span>
                ) : (
                  <span className="auth-cover">
                    <PaintingCover
                      onInk={(next) =>
                        setInks((now) =>
                          now.title === next.title && now.knockout === next.knockout ? now : next,
                        )
                      }
                      onPaint={(art) => {
                        setPainted((now) => (now?.id === art?.id ? now : art));
                        if (art) setSpine((now) => (now?.id === art.id ? now : art));
                        // Paper between paintings: the floor holds its colour and moves once, to the next.
                        if (art) onColour(art.halo);
                      }}
                    />
                    <span
                      className="auth-booktitle"
                      style={inks.title ? ({ color: inks.title } as CSSProperties) : undefined}
                    >
                      {WORKING_TITLE}
                    </span>
                    {author !== undefined && (
                      <span
                        className="auth-author"
                        ref={nameRef}
                        data-ghost={author ? undefined : true}
                        // Bare on the cover, in the title's ink, flipping with it over dark paint (AuthUp).
                        style={inks.title ? ({ color: inks.title } as CSSProperties) : undefined}
                      >
                        {author || "Your name"}
                      </span>
                    )}
                  </span>
                )}
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
