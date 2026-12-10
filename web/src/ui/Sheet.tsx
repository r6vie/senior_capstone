import { type ReactNode, useEffect, useId, useRef } from "react";
import "./Sheet.css";

// The bottom sheet (docs/design/system.md, "Trove on a phone"): it rises from below with a 3px top rule, a 14px top
// radius and a grab handle, over the scrim. It closes on a tap on the shade, a drag down, × or Escape.

const DRAG_CLOSE = 100;
const FLICK = 0.5;
const CLOSE_MS = 220;
const SPRING_MS = 180;

function stillness(): boolean {
  return Boolean(window.matchMedia?.("(prefers-reduced-motion: reduce)").matches);
}

export function Sheet({
  title,
  onClose,
  className,
  children,
}: {
  /** The sheet's heading, a caption at its top. */
  title: string;
  /** Called once the sheet has gone down. */
  onClose: () => void;
  className?: string;
  children: ReactNode;
}) {
  const titleId = useId();
  const dialog = useRef<HTMLDialogElement>(null);
  const panel = useRef<HTMLDivElement>(null);
  const shade = useRef<HTMLDivElement>(null);
  const body = useRef<HTMLDivElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const closing = useRef(false);
  const dragged = useRef(0);
  const done = useRef(onClose);
  done.current = onClose;

  const close = () => {
    if (closing.current) return;
    closing.current = true;
    const sheet = panel.current;
    if (!sheet?.animate || stillness()) {
      done.current();
      return;
    }
    const easing = "cubic-bezier(.4,0,1,1)";
    sheet.animate([{ transform: `translateY(${dragged.current}px)` }, { transform: "translateY(100%)" }], {
      duration: CLOSE_MS,
      easing,
      fill: "forwards",
    });
    shade.current?.animate([{ opacity: getComputedStyle(shade.current).opacity }, { opacity: 0 }], {
      duration: CLOSE_MS,
      easing,
      fill: "forwards",
    });
    setTimeout(() => done.current(), CLOSE_MS);
  };
  const closeRef = useRef(close);
  closeRef.current = close;

  useEffect(() => {
    const box = dialog.current;
    if (box && !box.open) box.showModal?.();
    heading.current?.focus({ preventScroll: true });
    // The page under the sheet stays where it is.
    const root = document.documentElement;
    const before = root.style.overflow;
    root.style.overflow = "hidden";
    return () => {
      root.style.overflow = before;
    };
  }, []);

  // Drag down from the top of the sheet, or anywhere once its own list is at its top, and it follows the finger.
  useEffect(() => {
    const sheet = panel.current;
    if (!sheet) return;
    let start: { y: number; t: number } | null = null;
    let last = { y: 0, t: 0 };
    let speed = 0;
    let following = false;
    const onStart = (event: TouchEvent) => {
      const touch = event.touches[0];
      if (!touch || closing.current || event.touches.length > 1) return;
      const inList = body.current?.contains(event.target as Node);
      start = inList && (body.current?.scrollTop ?? 0) > 0 ? null : { y: touch.clientY, t: event.timeStamp };
      last = { y: touch.clientY, t: event.timeStamp };
      speed = 0;
      following = false;
    };
    const onMove = (event: TouchEvent) => {
      const touch = event.touches[0];
      if (!start || !touch) return;
      const by = touch.clientY - start.y;
      if (!following) {
        // Up first is the list's own scroll; only a pull down moves the sheet.
        if (by < 0) {
          start = null;
          return;
        }
        if (by < 6) return;
        following = true;
      }
      event.preventDefault();
      const dt = event.timeStamp - last.t;
      if (dt > 0) speed = (touch.clientY - last.y) / dt;
      last = { y: touch.clientY, t: event.timeStamp };
      dragged.current = Math.max(0, by);
      sheet.style.transform = `translateY(${dragged.current}px)`;
    };
    const onEnd = () => {
      if (!start || !following) {
        start = null;
        return;
      }
      start = null;
      if (dragged.current > DRAG_CLOSE || speed > FLICK) {
        closeRef.current();
        return;
      }
      const from = dragged.current;
      dragged.current = 0;
      sheet.style.transform = "";
      sheet.animate?.([{ transform: `translateY(${from}px)` }, { transform: "translateY(0)" }], {
        duration: SPRING_MS,
        easing: "ease-out",
      });
    };
    sheet.addEventListener("touchstart", onStart, { passive: true });
    sheet.addEventListener("touchmove", onMove, { passive: false });
    sheet.addEventListener("touchend", onEnd);
    sheet.addEventListener("touchcancel", onEnd);
    return () => {
      sheet.removeEventListener("touchstart", onStart);
      sheet.removeEventListener("touchmove", onMove);
      sheet.removeEventListener("touchend", onEnd);
      sheet.removeEventListener("touchcancel", onEnd);
    };
  }, []);

  return (
    <dialog
      ref={dialog}
      className={`sheet${className ? ` ${className}` : ""}`}
      aria-labelledby={titleId}
      onCancel={(event) => {
        event.preventDefault();
        close();
      }}
    >
      {/* The shade is a target for the pointer only; × and Escape close the sheet from the keyboard. */}
      <div ref={shade} className="sheet-shade scrim" aria-hidden="true" onClick={close} />
      <div ref={panel} className="sheet-panel">
        <span className="sheet-grab" aria-hidden="true" />
        <div className="sheet-head">
          <h2 id={titleId} ref={heading} tabIndex={-1}>
            {title}
          </h2>
          <button type="button" className="sheet-close" aria-label="Close" onClick={close}>
            <svg viewBox="0 0 20 20" width="20" height="20" aria-hidden="true">
              <path d="M5 5l10 10M15 5L5 15" />
            </svg>
          </button>
        </div>
        <div ref={body} className="sheet-body">
          {children}
        </div>
      </div>
    </dialog>
  );
}
