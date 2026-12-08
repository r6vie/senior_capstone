import { ArtImage } from "../../ui/art/ArtImage";
import { artFor, coverInk } from "../../ui/art/bookArt";

export function BookObject({
  id,
  design,
  book,
  size,
  out,
  onOpen,
  onInterest,
  shelf,
  featured,
}: {
  /** Chooses the book's art (ui/art/bookArt.ts). */
  id: string;
  /** The design its author chose, if any. */
  design?: string | null;
  book: { title: string; authorName: string };
  size?: "lg";
  /** Open in front of the shelf: its place stays empty until it's put back. */
  out?: boolean;
  onOpen?: (element: HTMLButtonElement) => void;
  /** Pointed at or focused: likely to be opened, so its contents can be fetched ahead. */
  onInterest?: () => void;
  /** A book in a shelf's row, never drawn larger than the shelf book (176 px, 122 px on a phone): its cover may come
   *  from the shelf-size copy. Elsewhere a book can be scaled up, so it keeps the full cover. */
  shelf?: boolean;
  /** The book a screen is built around (the shelf's recommended book): its cover is fetched first. */
  featured?: boolean;
}) {
  const art = artFor(id, design);
  const small = shelf && size !== "lg" && art.shelfCover !== art.cover;
  const cover = (
    <span className="book-cover" style={coverInk(art)}>
      <ArtImage
        className="book-art"
        src={art.cover}
        srcSet={small ? `${art.shelfCover} 352w, ${art.cover} 472w` : undefined}
        sizes={small ? "(max-width: 719px) 122px, 176px" : undefined}
        fetchPriority={featured ? "high" : undefined}
      />
      <span className="book-title">{book.title}</span>
      <span className="book-author">{book.authorName}</span>
    </span>
  );
  if (!onOpen) {
    return (
      <div className={size === "lg" ? "book book-lg" : "book"} aria-hidden="true">
        {cover}
      </div>
    );
  }
  return (
    <button
      type="button"
      className={size === "lg" ? "book book-lg" : "book"}
      data-out={out || undefined}
      aria-label={`${book.title}, by ${book.authorName}`}
      onClick={(event) => onOpen(event.currentTarget)}
      onPointerEnter={onInterest}
      onFocus={onInterest}
    >
      {cover}
    </button>
  );
}
