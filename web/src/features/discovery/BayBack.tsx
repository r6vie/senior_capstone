import { type RefObject, useLayoutEffect, useState } from "react";
import { bayGrid, bookShade } from "../../ui/shade";
import { pageColours, Tone, type ToneGroup } from "../../ui/Tone";

// The library shelf is the bay (docs/design/system.md, "The bay and shadow 3", ShelfShadow; Josef 2026-12-07): a pale
// dot back behind the books, starting 26px above the tallest, over a 16px ink ledge. Each book's shadow is the back's
// own dots drawn bigger and darker beside its right edge (shadow 3), never a second pattern laid over the first. Both
// live inside the row's scroller, so they scroll with the books.

/** The back starts this far above the tallest book. */
const ABOVE = 26;

type Bay = { top: number; width: number; height: number; groups: ToneGroup[] };

export function BayBack({ row, books }: { row: RefObject<HTMLDivElement | null>; books: unknown }) {
  const [bay, setBay] = useState<Bay | null>(null);
  const [page] = useState(pageColours);

  // biome-ignore lint/correctness/useExhaustiveDependencies: measured again whenever the books change
  useLayoutEffect(() => {
    const element = row.current;
    if (!element) return;
    const measure = () => {
      const shelved = [...element.querySelectorAll<HTMLElement>(":scope > .book")];
      if (!shelved.length) {
        setBay(null);
        return;
      }
      // The books' own boxes, unaffected by a hover lift (offsets ignore transforms).
      const boxes = shelved.map((book) => ({
        x: book.offsetLeft,
        y: book.offsetTop,
        w: book.offsetWidth,
        h: book.offsetHeight,
        out: book.hasAttribute("data-out"),
      }));
      const top = Math.min(...boxes.map((box) => box.y)) - ABOVE;
      const foot = Math.max(...boxes.map((box) => box.y + box.h));
      const height = foot - top;
      const grid = bayGrid(height, page);
      setBay({
        top,
        width: element.scrollWidth,
        height,
        groups: boxes.map((box, index) => ({
          key: String(index),
          cells: bookShade(grid, box.x, box.y - top, box.w, box.h),
          hidden: box.out,
        })),
      });
    };
    measure();
    // Books arrive, leave and are taken out (data-out) after the first look; a row can also be laid out late.
    const sized = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(measure);
    sized?.observe(element);
    // Only the books count: the shade's own redraws are ignored, or each would ask for another.
    const ours = (node: Node) => node instanceof Element && Boolean(node.closest(".tone, .bay-back"));
    const changed =
      typeof MutationObserver === "undefined"
        ? null
        : new MutationObserver((records) => {
            const book = (record: MutationRecord) =>
              !ours(record.target) &&
              (record.type === "attributes" ||
                [...record.addedNodes, ...record.removedNodes].some((node) => !ours(node)));
            if (records.some(book)) measure();
          });
    changed?.observe(element, { childList: true, subtree: true, attributeFilter: ["data-out"] });
    return () => {
      sized?.disconnect();
      changed?.disconnect();
    };
  }, [row, books, page]);

  if (!bay) return null;
  const box = { top: `${bay.top}px`, width: `${bay.width}px`, height: `${bay.height}px` };
  return (
    <>
      <span className="bay-back" style={box} aria-hidden="true" />
      <Tone className="bay-tone" grid={bayGrid(bay.height, page)} groups={bay.groups} style={box} />
    </>
  );
}
