import { useEffect } from "react";

/** Names the browser tab after the page, "<title> · Trove", so tabs, history and screen readers can tell pages apart.
 *  When the page goes, the title it replaced comes back: an error page shown over a page, once recovered, leaves the
 *  tab named after that page again. */
export function usePageTitle(title: string) {
  useEffect(() => {
    const before = document.title;
    const mine = title ? `${title} · Trove` : "Trove";
    document.title = mine;
    return () => {
      // Only if nothing has named the tab since.
      if (document.title === mine) document.title = before;
    };
  }, [title]);
}
