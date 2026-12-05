import { Link } from "react-router-dom";
import wordmarkBar from "./brand/wordmark-bar.svg";

/** The lettered TROVE that leads every top bar home (docs/design/system.md, "Build handoff: the Trove brand"). An
 *  <img>, never inline: the brand SVGs reuse pattern and mask ids, and two inline copies on one page would clash. */
export function Wordmark() {
  return (
    <Link className="wordmark" to="/" aria-label="Trove home">
      <img src={wordmarkBar} alt="" width={120} height={44} />
    </Link>
  );
}
