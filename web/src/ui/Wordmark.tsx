import type { MouseEvent } from "react";
import { Link } from "react-router-dom";
import mark from "./brand/mark.svg";
import wordmarkBar from "./brand/wordmark-bar.svg";

/** The lettered TROVE that leads every top bar home (docs/design/system.md, "Build handoff: the Trove brand"). An
 *  <img>, never inline: the brand SVGs reuse pattern and mask ids, and two inline copies on one page would clash. */
export function Wordmark({ onClick }: { onClick?: (event: MouseEvent<HTMLAnchorElement>) => void }) {
  return (
    <Link className="wordmark" to="/" aria-label="Trove home" onClick={onClick}>
      <img className="wordmark-word" src={wordmarkBar} alt="" width={120} height={44} />
      {/* A phone's header while searching shows the T mark instead, to leave the row to the search bar. */}
      <img className="wordmark-mark" src={mark} alt="" width={30} height={41} />
    </Link>
  );
}
