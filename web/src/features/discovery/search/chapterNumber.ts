import { useEffect, useState } from "react";
import { loadBook } from "../bookPreload";

/** The number of a book's chapter ("Chapter 2"), once the book's chapters are known. */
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
