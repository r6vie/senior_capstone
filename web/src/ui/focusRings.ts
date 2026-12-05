// Focus rings are for the keyboard. Safari treats focus moved by script after a tap (a dialog opening, a menu, a
// page's heading) as keyboard focus and draws the ring (audit m5), so the page remembers how it is being used: a
// touch screen starts without rings, and Tab or an arrow key brings them back.
const NAVIGATION = /^(Tab|Arrow|Home$|End$|PageUp$|PageDown$|Escape$)/;

export function watchFocusRings(root: HTMLElement = document.documentElement): () => void {
  const touch = window.matchMedia?.("(hover: none) and (pointer: coarse)").matches ?? false;
  if (touch) root.dataset.touch = "";
  const pointed = (event: PointerEvent) => {
    if (event.pointerType === "mouse") delete root.dataset.touch;
    else root.dataset.touch = "";
  };
  const typed = (event: KeyboardEvent) => {
    if (NAVIGATION.test(event.key)) delete root.dataset.touch;
  };
  window.addEventListener("pointerdown", pointed, { capture: true, passive: true });
  window.addEventListener("keydown", typed, { capture: true });
  return () => {
    window.removeEventListener("pointerdown", pointed, { capture: true });
    window.removeEventListener("keydown", typed, { capture: true });
  };
}
