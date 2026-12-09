import { type RefObject, useLayoutEffect } from "react";

// One view for a question (Josef, 2026-12-08): the answer box grows with the words, easing, until the page would no
// longer fit the window, and from there the words scroll inside it, the
// Librarian's ink with them. The page's own rules say how tall the box would be for its words; this eases it there and
// stops it at the room.

/** Within this of the foot of the words, past the field's own padding and its last line (the browser shows a caret
 *  there and no further), counts as reading the end: new words there are followed. */
const AT_END = 6;

export function useCappedBox(box: RefObject<HTMLDivElement | null>, value: string) {
  useLayoutEffect(() => {
    const holder = box.current;
    const field = holder?.querySelector<HTMLElement>(".lib-field");
    if (!holder || !field || typeof ResizeObserver === "undefined") return;
    let following = true;
    let shown = 0;
    let frame = 0;

    /** About how tall the words, with the field's padding and border under them, need the box to be. */
    const needed = () => {
      const range = document.createRange();
      range.selectNodeContents(field);
      const words = range.getBoundingClientRect?.();
      if (!words?.height) return 0;
      const top = holder.getBoundingClientRect().top - holder.scrollTop;
      const style = getComputedStyle(field);
      const under = holder.querySelector<HTMLElement>('.lib-margin[data-at="below"]');
      return (
        words.bottom -
        top +
        (Number.parseFloat(style.paddingBottom) || 0) +
        (Number.parseFloat(style.borderBottomWidth) || 0) +
        (under ? under.offsetHeight + 16 : 0)
      );
    };

    const resize = () => {
      // The height the page's own rules give the box for these words, measured with no height of ours.
      // Where the box was last seen: with a height of ours, where it is now (part way through easing, maybe); left to
      // the layout, where the last fit left it, since the layout has already moved it for the new words.
      const before = holder.style.height
        ? holder.getBoundingClientRect().height
        : shown || holder.getBoundingClientRect().height;
      // Measuring lets the box out to its whole height for a moment, which would drop its scroll to the top.
      const read = holder.scrollTop;
      holder.dataset.measuring = "";
      holder.style.height = "";
      const natural = holder.getBoundingClientRect().height;
      // A box the page's own layout makes taller than its words (a phone's box runs down to the foot of the screen) is
      // left to that layout, so it takes any change around it (the foot growing as dictation starts) in the same frame.
      if (needed() < natural - 6) {
        delete holder.dataset.measuring;
        delete holder.dataset.scroll;
        holder.scrollTop = read;
        shown = natural;
        return;
      }
      // As tall as it can be with the page still on one screen (in the visual viewport, so above a phone's keys), and
      // never less than its own least height.
      const page = document.scrollingElement?.scrollHeight ?? 0;
      const view = window.visualViewport?.height ?? window.innerHeight;
      const least = Number.parseFloat(getComputedStyle(field).minHeight) || 0;
      const room = Math.floor(Math.max(least, natural - Math.max(0, page - view)));
      let target = Math.min(natural, room);
      // A pixel either way is rounding, not words: the box holds still.
      if (Math.abs(target - before) < 1.5) target = before;
      // Then eased there from where it was; but made smaller for want of room (the foot grew, the window shrank) at
      // once, before the page can scroll.
      holder.style.height = `${before}px`;
      void holder.offsetHeight;
      if (target >= before || target >= natural) delete holder.dataset.measuring;
      holder.style.height = `${target}px`;
      void holder.offsetHeight;
      delete holder.dataset.measuring;
      if (natural > room + 1) holder.dataset.scroll = "";
      else delete holder.dataset.scroll;
      holder.scrollTop = read;
      shown = target;
      const end = holder.scrollHeight - target;
      if (following && holder.dataset.scroll !== undefined && Math.abs(holder.scrollTop - end) > 1)
        // At once, a line at a time, as a textarea follows its words: an eased scroll would be overtaken by the next
        // word, and its steps would read as the member scrolling away.
        holder.scrollTop = end;
    };

    const later = () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(resize);
    };
    // In the same frame as the change, so the page never has a frame with too little room.
    const grown = resize;
    const resized = later;
    // A member who scrolls up to read is left there; at the end, the words are followed as they come.
    const scrolled = () => {
      // Against the height the box is easing to, not the one it has on the way.
      const high = Number.parseFloat(holder.style.height) || holder.clientHeight;
      const style = getComputedStyle(field);
      const slack =
        (Number.parseFloat(style.paddingBottom) || 0) + (Number.parseFloat(style.lineHeight) || 30);
      following = holder.scrollTop + high >= holder.scrollHeight - slack - AT_END;
    };

    resize();
    const watch = new ResizeObserver(grown);
    watch.observe(field);
    // Whatever else changes the page's height: the foot (dictating adds to it), the question over the box.
    const page = holder.closest(".iv-ask");
    for (const part of page?.querySelectorAll(".lib-afoot, .iv-question, .lib-msgs") ?? [])
      watch.observe(part);
    holder.addEventListener("scroll", scrolled, { passive: true });
    holder.addEventListener("words", grown);
    holder.addEventListener("transitionend", grown);
    window.addEventListener("resize", resized);
    window.addEventListener("iv-room", resized);
    window.visualViewport?.addEventListener("resize", resized);
    return () => {
      cancelAnimationFrame(frame);
      watch.disconnect();
      holder.removeEventListener("scroll", scrolled);
      holder.removeEventListener("words", grown);
      holder.removeEventListener("transitionend", grown);
      window.removeEventListener("resize", resized);
      window.removeEventListener("iv-room", resized);
      window.visualViewport?.removeEventListener("resize", resized);
      holder.style.height = "";
      delete holder.dataset.scroll;
    };
  }, [box]);

  // Words in or out, by typing or by dictation.
  useLayoutEffect(() => {
    box.current?.dispatchEvent(new CustomEvent("words", { detail: value.length }));
  }, [box, value]);
}
