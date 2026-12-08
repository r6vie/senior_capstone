import { type RefObject, useLayoutEffect, useRef, useState } from "react";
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
  // The row's own ref is attached only after this component's layout effect runs (a parent's ref comes after its
  // children's effects), so on a first render that never repeats it would be null and the bay never drawn. A marker
  // of our own is attached in time, and its parent is the row.
  const marker = useRef<HTMLSpanElement>(null);

  // biome-ignore lint/correctness/useExhaustiveDependencies: measured again whenever the books change
  useLayoutEffect(() => {
    const element = row.current ?? marker.current?.parentElement;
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
        })),
      });
    };
    measure();
    // Books arrive, leave and are taken out (data-out) after the first look; a row can also be laid out late.
    const sized = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(measure);
    sized?.observe(element);
    // Only the books count: the shade's own redraws are ignored, or each would ask for another.
    const ours = (node: Node) =>
      node instanceof Element && Boolean(node.closest(".tone, .bay-back, .bay-marker"));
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

  if (!bay) return <span ref={marker} className="bay-marker" hidden />;
  const box = { top: `${bay.top}px`, width: `${bay.width}px`, height: `${bay.height}px` };
  return (
    <>
      <span ref={marker} className="bay-marker" hidden />
      <span className="bay-back" style={box} aria-hidden="true" />
      <Tone className="bay-tone" grid={bayGrid(bay.height, page)} groups={bay.groups} style={box} />
    </>
  );
}
