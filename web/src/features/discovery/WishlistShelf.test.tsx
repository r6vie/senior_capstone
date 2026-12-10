import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { BookCard } from "./BookReader";
import { WishlistShelf } from "./WishlistShelf";

const card = (id: string) => ({ id, title: `Book ${id}`, author_name: "A. Author" }) as BookCard;

function shelf(books: BookCard[], holding: boolean) {
  return (
    <WishlistShelf books={books} holding={holding}>
      {(shown) => (
        <ul>
          {shown.map((book) => (
            <li key={book.id}>{book.title}</li>
          ))}
        </ul>
      )}
    </WishlistShelf>
  );
}
const titles = () => screen.queryAllByRole("listitem").map((item) => item.textContent);

describe("WishlistShelf", () => {
  it("is not there with no books, and comes when one is added", () => {
    const { rerender } = render(shelf([], false));
    expect(titles()).toEqual([]);
    rerender(shelf([card("a")], false));
    expect(titles()).toEqual(["Book a"]);
  });

  it("keeps a book taken off at its place while a book is open, and lets it go once closed", () => {
    const { rerender } = render(shelf([card("a"), card("b"), card("c")], true));
    rerender(shelf([card("a"), card("c")], true));
    expect(titles()).toEqual(["Book a", "Book b", "Book c"]);
    // Added while open: shown at once, the book taken off still in its place.
    rerender(shelf([card("d"), card("a"), card("c")], true));
    expect(titles()).toEqual(["Book d", "Book a", "Book b", "Book c"]);
    // Closed: without animations (here, or with reduced motion) it goes at once.
    rerender(shelf([card("d"), card("a"), card("c")], false));
    expect(titles()).toEqual(["Book d", "Book a", "Book c"]);
  });

  it("stays while open when its last book is taken off, then goes", () => {
    const { rerender } = render(shelf([card("a")], true));
    rerender(shelf([], true));
    expect(titles()).toEqual(["Book a"]);
    rerender(shelf([], false));
    expect(titles()).toEqual([]);
  });
});
