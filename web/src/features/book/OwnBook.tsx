import { type CSSProperties, Fragment, type ReactNode, useEffect, useRef, useState } from "react";
import { ArtImage } from "../../ui/art/ArtImage";
import { type BookArt, coverInk, pageInk } from "../../ui/art/bookArt";
import { useNarrow } from "../../ui/useNarrow";
import type { BookEdit, ChapterEdit, DraftBook } from "../interview/interviewClient";
import { AutoField, OpenBook } from "../interview/RevealParts";

// My book D2 (approved by Josef 2026-11-23): the shelf's own open book, opened to its author and written in where it
// is. The title page carries the book's design and the pen that changes it; the contents end with the back cover;
// a chapter or the back cover opens on the right with the contents beside it. Everything saves as it's typed.
// On a phone (docs/design/system.md, "Trove on a phone"): one page at a time under tabs that stick, the cover first.

type Page = { kind: "cover" } | { kind: "contents" } | { kind: "chapter"; id: string } | { kind: "back" };

function PenIcon() {
  return (
    <svg viewBox="0 0 20 20" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor">
      <path d="M3 17l1-4L14 3l3 3L7 16l-4 1z" strokeWidth="2" strokeLinejoin="round" />
      <path d="M12 5l3 3" strokeWidth="2" />
    </svg>
  );
}

export function OwnBook({
  book,
  art,
  canRemove,
  onEditBook,
  onEditChapter,
  onRemove,
  onDesign,
}: {
  book: DraftBook;
  art: BookArt | null;
  canRemove: boolean;
  onEditBook: (edit: BookEdit) => Promise<void>;
  onEditChapter: (chapterId: string, edit: ChapterEdit) => Promise<void>;
  /** Saves under way have landed by the time this is called. */
  onRemove: (chapterId: string) => Promise<void>;
  /** The pen on the art: the book closes and the designs open. */
  onDesign: () => void;
}) {
  const narrow = useNarrow();
  const [chosenPage, setPage] = useState<Page>(() => ({ kind: narrow ? "cover" : "contents" }));
  // The spread has no cover page: its title page is the contents' left-hand page.
  const page: Page = !narrow && chosenPage.kind === "cover" ? { kind: "contents" } : chosenPage;
  const tabRow = useRef<HTMLElement>(null);
  const [confirming, setConfirming] = useState(false);
  const pending = useRef(new Set<Promise<void>>());
  const [lost, setLost] = useState<string | null>(null);
  const track = (save: Promise<void>) => {
    pending.current.add(save);
    save
      .catch((reason) => setLost(reason instanceof Error ? reason.message : "That didn't save. Try again."))
      .finally(() => pending.current.delete(save));
  };
  const settled = () => Promise.allSettled([...pending.current]);
  // Moving to another page puts the keyboard on its heading, rather than on a button that's gone.
  const heading = useRef<HTMLHeadingElement>(null);
  const moved = useRef(false);
  // biome-ignore lint/correctness/useExhaustiveDependencies: runs when the page changes, by design
  useEffect(() => {
    if (!moved.current) return;
    heading.current?.focus({ preventScroll: true });
    const row = tabRow.current;
    if (!row) return;
    // A new page starts at its top, under the tabs, and its tab is in view in the row.
    const holder = row.parentElement;
    if (holder && holder.getBoundingClientRect().top < 0)
      window.scrollTo({ top: window.scrollY + holder.getBoundingClientRect().top });
    row
      .querySelector<HTMLElement>("[aria-current]")
      ?.scrollIntoView?.({ block: "nearest", inline: "nearest" });
  }, [chosenPage]);
  const chapter = page.kind === "chapter" ? book.chapters.find((item) => item.id === page.id) : undefined;
  const at = chapter ? book.chapters.indexOf(chapter) : -1;
  useEffect(() => {
    if (page.kind === "chapter" && !chapter) setPage({ kind: "contents" });
  }, [page, chapter]);
  const go = (next: Page) => {
    moved.current = true;
    setConfirming(false);
    setPage(next);
  };
  const hasBack = book.blurb !== null;
  const current = (next: Page) =>
    next.kind === page.kind && (next.kind !== "chapter" || (page.kind === "chapter" && page.id === next.id))
      ? true
      : undefined;
  // The pages in order, for the lifted corners: contents, each chapter, then the back cover.
  const order: Page[] = [
    { kind: "contents" },
    ...book.chapters.map((item): Page => ({ kind: "chapter", id: item.id })),
    ...(hasBack ? [{ kind: "back" } as Page] : []),
  ];
  const here = order.findIndex((item) => current(item));
  const after = order[here + 1];
  const before = here > 0 ? order[here - 1] : undefined;

  const tabs = (
    <nav className="rv-tabs" aria-label="Pages of this book">
      <button
        type="button"
        aria-current={current({ kind: "contents" }) && "page"}
        onClick={() => go({ kind: "contents" })}
      >
        Contents
      </button>
      {book.chapters.map((item, index) => (
        <button
          key={item.id}
          type="button"
          aria-label={`Chapter ${index + 1}`}
          aria-current={current({ kind: "chapter", id: item.id }) && "page"}
          onClick={() => go({ kind: "chapter", id: item.id })}
        >
          {index + 1}
        </button>
      ))}
      {hasBack && (
        <button
          type="button"
          aria-current={current({ kind: "back" }) && "page"}
          onClick={() => go({ kind: "back" })}
        >
          Back cover
        </button>
      )}
    </nav>
  );

  /** The contents: in full on their own page, compact beside an open chapter. */
  const contents = (compact: boolean) => (
    <ol className={compact ? "rv-toc mb-toc-compact" : "rv-toc"}>
      {book.chapters.map((item, index) => (
        <li key={item.id} style={{ "--i": index } as CSSProperties}>
          <button
            type="button"
            aria-current={current({ kind: "chapter", id: item.id }) && "page"}
            onClick={() => go({ kind: "chapter", id: item.id })}
          >
            <b>{index + 1}</b>
            <span className="rv-toc-t">{item.title}</span>
            <i aria-hidden="true">›</i>
            {!compact && <span className="rv-toc-s">{item.summary}</span>}
          </button>
        </li>
      ))}
      {hasBack && (
        <li className="rv-toc-back">
          <button
            type="button"
            aria-current={current({ kind: "back" }) && "page"}
            onClick={() => go({ kind: "back" })}
          >
            <b />
            <span className="rv-toc-t">Back cover</span>
            <i aria-hidden="true">›</i>
            {!compact && <span className="rv-toc-s">{book.blurb}</span>}
          </button>
        </li>
      )}
    </ol>
  );

  const removal = chapter && canRemove && (
    <div className="rv-confirm">
      {confirming ? (
        <>
          <b>Remove this chapter?</b>
          <button
            type="button"
            className="button button-quiet"
            aria-label={`Remove ${chapter.title}`}
            onClick={async () => {
              setConfirming(false);
              await settled();
              moved.current = true;
              await onRemove(chapter.id);
            }}
          >
            Remove
          </button>
          <button type="button" className="button button-quiet" onClick={() => setConfirming(false)}>
            Keep it
          </button>
        </>
      ) : (
        <button type="button" className="button button-quiet" onClick={() => setConfirming(true)}>
          Remove this chapter
        </button>
      )}
    </div>
  );

  if (narrow) {
    const tab = (target: Page, name: ReactNode, label?: string) => (
      <button
        type="button"
        aria-label={label}
        aria-current={current(target) && "page"}
        onClick={() => go(target)}
      >
        {name}
      </button>
    );
    let leaf: ReactNode;
    if (page.kind === "cover") {
      leaf = (
        <>
          <h2 className="iv-visually-hidden" ref={heading} tabIndex={-1}>
            Cover
          </h2>
          <div className="mb-stage">
            <div className="mb-stage-book">
              <span className="book mb-cover-book" aria-hidden="true">
                <span className="book-cover" style={art ? coverInk(art) : undefined}>
                  {art && <ArtImage className="book-art" src={art.cover} />}
                  <span className="book-title">{book.title}</span>
                  <span className="book-author">{book.authorName}</span>
                </span>
              </span>
              <button
                type="button"
                className="mb-pen mb-pen-round"
                aria-label="Change the cover"
                onClick={onDesign}
              >
                <PenIcon />
              </button>
            </div>
            <div className="ledge" />
          </div>
          <div className="mb-fields">
            <AutoField
              label="Title"
              shown
              grow
              track={track}
              className="mb-f-title"
              value={book.title}
              onSave={(title) => onEditBook({ title })}
            />
            {hasBack && (
              <AutoField
                label="Blurb"
                shown
                grow
                track={track}
                value={book.blurb ?? ""}
                onSave={(blurb) => onEditBook({ blurb })}
              />
            )}
          </div>
        </>
      );
    } else if (page.kind === "contents") {
      leaf = (
        <>
          <h2 className="iv-visually-hidden" ref={heading} tabIndex={-1}>
            Contents
          </h2>
          {contents(false)}
        </>
      );
    } else if (chapter) {
      leaf = (
        <>
          <span className="mb-num" aria-hidden="true">
            {at + 1}
          </span>
          <h2 className="iv-visually-hidden" ref={heading} tabIndex={-1}>
            Chapter {at + 1}
          </h2>
          <div className="mb-fields">
            <AutoField
              key={`t-${chapter.id}`}
              label="Chapter title"
              shown
              grow
              track={track}
              className="mb-f-title"
              value={chapter.title}
              onSave={(title) => onEditChapter(chapter.id, { title })}
            />
            <AutoField
              key={`s-${chapter.id}`}
              label="Text"
              shown
              grow
              track={track}
              className="mb-f-text"
              // The chapter's own text once it's written; until then its summary stands in, and is what's edited.
              value={chapter.body ?? chapter.summary}
              onSave={(text) => onEditChapter(chapter.id, chapter.body ? { body: text } : { summary: text })}
            />
          </div>
          {removal}
        </>
      );
    } else {
      leaf = (
        <>
          <h2 className="iv-visually-hidden" ref={heading} tabIndex={-1}>
            Back cover
          </h2>
          <div className="mb-fields">
            <AutoField
              label="Back cover"
              shown
              grow
              track={track}
              className="mb-f-text"
              value={book.blurb ?? ""}
              onSave={(blurb) => onEditBook({ blurb })}
            />
          </div>
        </>
      );
    }
    return (
      <div className="mb-own mb-phone" data-page={page.kind}>
        <nav className="mb-tabs" aria-label="Pages of this book" ref={tabRow}>
          {tab({ kind: "cover" }, "Cover")}
          {tab({ kind: "contents" }, "Contents")}
          {book.chapters.map((item, index) => (
            <Fragment key={item.id}>
              {tab({ kind: "chapter", id: item.id }, index + 1, `Chapter ${index + 1}`)}
            </Fragment>
          ))}
          {hasBack && tab({ kind: "back" }, "Back cover")}
        </nav>
        <div className="mb-leaf">{leaf}</div>
        {lost && (
          <p className="message message-error rv-problem" role="alert">
            <span>!</span>
            <span>{lost}</span>
          </p>
        )}
      </div>
    );
  }

  let left: ReactNode;
  let right: ReactNode;
  if (page.kind === "contents") {
    left = (
      <div className="rv-titlepage mb-titlepage" style={art ? pageInk(art) : undefined}>
        <AutoField
          label="Title"
          track={track}
          className="rv-booktitle"
          value={book.title}
          onSave={(title) => onEditBook({ title })}
        />
        <p className="rv-by mb-by">by {book.authorName}</p>
      </div>
    );
    right = (
      <>
        <h2 className="ib-pname" ref={heading} tabIndex={-1}>
          Contents
        </h2>
        {contents(false)}
      </>
    );
  } else {
    left = (
      <>
        <h2 className="ib-pname">Contents</h2>
        {contents(true)}
      </>
    );
    right = chapter ? (
      <div className="rv-chapter">
        <span className="rv-num" aria-hidden="true">
          {at + 1}
        </span>
        <h2 className="iv-visually-hidden" ref={heading} tabIndex={-1}>
          Chapter {at + 1}
        </h2>
        <AutoField
          key={`t-${chapter.id}`}
          label={`Chapter ${at + 1} title`}
          track={track}
          className="rv-ct"
          value={chapter.title}
          onSave={(title) => onEditChapter(chapter.id, { title })}
        />
        <AutoField
          key={`s-${chapter.id}`}
          label={`Chapter ${at + 1} text`}
          track={track}
          className="rv-text"
          long
          grow
          // The chapter's own text once it's written; until then its summary stands in, and is what's edited.
          value={chapter.body ?? chapter.summary}
          onSave={(text) => onEditChapter(chapter.id, chapter.body ? { body: text } : { summary: text })}
        />
        {removal}
      </div>
    ) : (
      <div className="rv-back">
        <h2 className="ib-pname" ref={heading} tabIndex={-1}>
          Back cover
        </h2>
        <AutoField
          label="Back cover"
          track={track}
          className="rv-text"
          long
          grow
          value={book.blurb ?? ""}
          onSave={(blurb) => onEditBook({ blurb })}
        />
      </div>
    );
  }

  return (
    <div className="mb-own" data-page={page.kind}>
      <OpenBook
        label="Your book"
        left={
          <>
            {page.kind === "contents" && art && <ArtImage className="mb-page-art" src={art.page} />}
            {left}
            {page.kind === "contents" && (
              <button type="button" className="mb-pen" aria-label="Change the design" onClick={onDesign}>
                <PenIcon />
              </button>
            )}
            {before && (
              <button
                type="button"
                className="mb-curl mb-curl-back"
                aria-label="Turn back a page"
                onClick={() => go(before)}
              />
            )}
          </>
        }
        right={
          <>
            <div className="ib-head ib-head-right">{tabs}</div>
            {right}
            {after && (
              <button
                type="button"
                className="mb-curl"
                aria-label="Turn the page"
                onClick={() => go(after)}
              />
            )}
          </>
        }
      />
      {lost && (
        <p className="message message-error rv-problem" role="alert">
          <span>!</span>
          <span>{lost}</span>
        </p>
      )}
    </div>
  );
}
