import { useEffect, useState } from "react";

/** The phone layout's breakpoint (docs/design/system.md: "Breakpoint: below 720px"). */
export const NARROW_QUERY = "(max-width: 719px)";

/** Whether the screen is phone width, kept current as it changes (a rotated phone, a resized window). */
export function useNarrow(): boolean {
  const [narrow, setNarrow] = useState(() => Boolean(window.matchMedia?.(NARROW_QUERY).matches));
  useEffect(() => {
    const list = window.matchMedia?.(NARROW_QUERY);
    if (!list) return;
    const change = () => setNarrow(list.matches);
    change();
    list.addEventListener?.("change", change);
    return () => list.removeEventListener?.("change", change);
  }, []);
  return narrow;
}
