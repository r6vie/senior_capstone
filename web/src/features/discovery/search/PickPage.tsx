import { useEffect, useState } from "react";
import { Spectacles } from "../../../ui/Spectacles";
import type { BookCard } from "../BookReader";
import { loadBook } from "../bookPreload";
import type { Pick } from "./contract";

// The page that slides out from under a picked book (system.md, "The Librarian's pick"): the Librarian's line, a rule,
// the author's own sentence, where it comes from, and the one red button. A book that isn't a pick (one the member
// points at on the shelf) shows its back cover instead, under the same button.

function firstName(full: string): string {
  return full.trim().split(/\s+/)[0] ?? full;
}

/** "Ch. 2 · <title>", once the book's chapters are known. */
export function useChapterNumber(bookId: string, chapterId: string | undefined): number | null {
  const [number, setNumber] = useState<number | null>(null);
  useEffect(() => {
    setNumber(null);
    if (!chapterId) return;
    let live = true;
    loadBook(bookId)
      .then(({ data }) => {
        const at = data?.chapters.findIndex((chapter) => chapter.id === chapterId) ?? -1;
        if (live && at >= 0) setNumber(at + 1);
      })
      .catch(() => undefined);
    return () => {
      live = false;
    };
  }, [bookId, chapterId]);
  return number;
}

export function PickPage({
  card,
  pick,
  picks,
  at,
  onShow,
  onOpen,
}: {
  card: BookCard;
  pick: Pick | null;
  /** How many picks there are, for the pager dots; one shows none. */
  picks: number;
  at: number;
  onShow?: (index: number) => void;
  onOpen: (element: HTMLElement) => void;
}) {
  const number = useChapterNumber(card.id, pick?.chapter_id);
  const name = firstName(card.author_name);
  return (
    <article className="sh-page" aria-label={`${card.title}, by ${card.author_name}`}>
      {pick ? (
        <>
          <p className="sh-page-why">
            <Spectacles />
            <span>{pick.why}</span>
          </p>
          <hr />
          <blockquote className="sh-page-quote">“{pick.sentence}”</blockquote>
          <p className="sh-page-from">
            {card.author_name}
            {number ? ` · Ch. ${number}` : ""} · {pick.chapter_title}
          </p>
        </>
      ) : (
        <>
          <p className="sh-page-title">{card.title}</p>
          <hr />
          {card.blurb && <p className="sh-page-blurb">{card.blurb}</p>}
          <p className="sh-page-from">{card.author_name}</p>
        </>
      )}
      <div className="sh-page-foot">
        <button
          type="button"
          className="button button-primary"
          onClick={(event) => onOpen(event.currentTarget)}
        >
          Open {name}’s book
        </button>
        {picks > 1 && (
          <fieldset className="sh-dots" aria-label="Picks">
            {Array.from({ length: picks }, (_, index) => (
              <button
                // biome-ignore lint/suspicious/noArrayIndexKey: a dot per pick, in order
                key={index}
                type="button"
                aria-label={`Pick ${index + 1} of ${picks}`}
                aria-current={index === at || undefined}
                onClick={() => onShow?.(index)}
              />
            ))}
          </fieldset>
        )}
      </div>
    </article>
  );
}
