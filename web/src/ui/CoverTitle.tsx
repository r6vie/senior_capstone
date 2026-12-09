import { type CSSProperties, type HTMLAttributes, useLayoutEffect, useRef, useState } from "react";

// A cover's title, set whole (Josef, 2026-12-09): a title whose longest word is wider than the cover's measure is set
// just small enough for that word to fit, and every other title is as it was. Words never break and never hyphenate.
// The fit is a ratio of the cover's own type, so it holds at every size a cover is drawn; it is measured on the real
// font, in the cover's own type, once the fonts are in. books/covers.py does the same for the covers in emails.

let canvas: HTMLCanvasElement | null = null;

/** How much of the title's type the longest word can take and still fit the measure: 1 at most. */
export function titleFit(title: string, style: CSSStyleConfiguration, measure: number): number {
  if (!measure) return 1;
  canvas ??= document.createElement("canvas");
  const paint = canvas.getContext?.("2d");
  if (!paint) return 1;
  paint.font = `${style.fontStyle} ${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
  const size = Number.parseFloat(style.fontSize) || 0;
  const tracking = style.letterSpacing === "normal" ? 0 : Number.parseFloat(style.letterSpacing) || 0;
  const words = (style.textTransform === "uppercase" ? title.toUpperCase() : title).split(/\s+/);
  let widest = 0;
  for (const word of words) widest = Math.max(widest, paint.measureText(word).width + tracking * word.length);
  if (!size || widest <= measure) return 1;
  // A hair under, so rounding in the browser's own layout never puts the last letter over.
  return Math.floor((measure / widest) * 1000) / 1000 - 0.002;
}

type CSSStyleConfiguration = Pick<
  CSSStyleDeclaration,
  "fontStyle" | "fontWeight" | "fontSize" | "fontFamily" | "letterSpacing" | "textTransform"
>;

/** A book's title on its cover: `.book-title`, its words fitted whole. */
export function CoverTitle({
  title,
  className = "",
  ...rest
}: { title: string } & HTMLAttributes<HTMLSpanElement>) {
  const outer = useRef<HTMLSpanElement>(null);
  const [fit, setFit] = useState(1);

  useLayoutEffect(() => {
    const element = outer.current;
    if (!element) return;
    let live = true;
    const measure = () => {
      if (!live) return;
      const style = getComputedStyle(element);
      setFit(titleFit(title, style, element.clientWidth));
    };
    measure();
    void document.fonts?.ready.then(measure);
    // Its measure changes only with the cover, and the fit with it is a ratio: this catches a cover drawn at another
    // proportion (a phone's) without measuring every frame of a scale.
    const watch = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(measure);
    watch?.observe(element);
    return () => {
      live = false;
      watch?.disconnect();
    };
  }, [title]);

  return (
    <span ref={outer} className={`book-title ${className}`.trim()} {...rest}>
      {fit < 1 ? (
        <span className="book-title-fit" style={{ "--title-fit": fit } as CSSProperties}>
          {title}
        </span>
      ) : (
        title
      )}
    </span>
  );
}
