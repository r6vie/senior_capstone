import {
  type CSSProperties,
  forwardRef,
  useEffect,
  useImperativeHandle,
  useLayoutEffect,
  useRef,
  useState,
} from "react";
import { ArtImage } from "../../../ui/art/ArtImage";
import { type BookArt, coverInk } from "../../../ui/art/bookArt";
import { reducedMotion } from "../../interview/librarian/pen";
import "./Book3D.css";
import { CoverTitle } from "../../../ui/CoverTitle";
import { drawCoverFrame, drawSpineFrame } from "./spineFrame";

// The one book of the reveal and the Design studio (StartRevealOne and StartStudio, approved by Josef 2026-12-07): a
// watercolour book in 3D, standing on the page's floor of dots (ui/Floor.tsx). It is one element the whole way: it arrives, floats,
// changes title and design in place, moves between places (`place`) by easing there, and comes to rest facing front
// before the open book takes over from it in the same place and size (`settle`).

/** The arrival (StartRevealOne, frame 1): it rises slowly and settles into place on a long, soft ease-out
 *  (Book3D.css, b3-rise), painting itself in from the moment it appears; then the title. (Josef, 2026-12-10: it rose
 *  too fast, and the drawing waited until it had landed.) */
const FLY_MS = 2200;
/** From the rise's start: once the book's head has come up over the foot of the screen. */
const PAINT_FROM_MS = 120;
const TITLE_IN_MS = 600;
/** A new design: back to paper first (DesignPicker's timing, kept), then its clip paints it in. */
const TO_PAPER_MS = 400;
/** A clip that can't start in this long (slow connection, autoplay refused) gives way to the still cover. */
const CLIP_WAIT_MS = 1500;
/** Moving between places: transform only, slow and soft at both ends (Josef, 2026-12-10: "much more slowly move to the
 *  left when the options appear"). */
const MOVE_MS = 1500;
const MOVE_EASE = "cubic-bezier(0.4, 0, 0.15, 1)";
/** Easing the float and the turn to rest before the opening. */
const SETTLE_MS = 450;
/** A changed title crossfades on the same cover, its name with it: they are one layer, so the name takes the new
 *  title's place in the same frame (Josef, 2026-12-10: the name snapped into place late). */
const TITLE_SWAP_MS = 400;

type Phase = "still" | "paper" | "paint";

export interface Book3DHandle {
  /** Eases the float and the three-quarter turn to rest, facing front, and gives the front cover's box. Asked again
   *  once at rest, it answers at once. */
  settle(): Promise<DOMRect | null>;
  /** Back to floating and turned, if the opening it came to rest for isn't happening after all. */
  release(): void;
}

const wait = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

export const Book3D = forwardRef<
  Book3DHandle,
  {
    art: BookArt;
    title: string;
    author: string;
    /** Where the book stands. A change eases it from its old place and size to the new one. */
    place: string;
    /** Plays the arrival once, on mount. */
    arrive?: boolean;
    /** How long the arrival waits before it rises, for something on screen to finish leaving first. */
    arriveAfter?: number;
    /** Whether a changed title crossfades (the default) or simply changes, as while it's being typed. */
    fadeTitle?: boolean;
    /** Whether a new design paints itself in with its clip (else it simply fades in). */
    paint?: boolean;
    /** Called when the arrival is over (at once without one, or with reduced motion). */
    onArrived?: () => void;
  }
>(function Book3D(
  { art, title, author, place, arrive = false, arriveAfter = 0, paint = true, fadeTitle = true, onArrived },
  ref,
) {
  const arriving = arrive && !reducedMotion();
  const slot = useRef<HTMLDivElement>(null);
  const mover = useRef<HTMLDivElement>(null);
  const float = useRef<HTMLDivElement>(null);
  const book = useRef<HTMLDivElement>(null);
  const front = useRef<HTMLDivElement>(null);
  const video = useRef<HTMLVideoElement>(null);

  // ---------- The cover: still, back to paper, or painting itself in ----------
  const [shown, setShown] = useState(art);
  const [phase, setPhase] = useState<Phase>(arriving ? "paper" : "still");
  // A new choice cut into a clip: the half-painted cover goes straight to paper, never back to the last still.
  const [cut, setCut] = useState(false);
  // The title and name: hidden until the arrival's paint-in has finished.
  const [typeShown, setTypeShown] = useState(!arriving);
  const [arrived, setArrived] = useState(!arriving);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  // biome-ignore lint/correctness/useExhaustiveDependencies: the arrival plays once, on mount
  useEffect(() => {
    if (!arriving) {
      onArrived?.();
      return;
    }
    const paint = setTimeout(() => setPhase(art.anim ? "paint" : "still"), arriveAfter + PAINT_FROM_MS);
    return () => clearTimeout(paint);
  }, []);

  // The paint-in over (or given up): the title and name fade in, and then the arrival is over.
  // biome-ignore lint/correctness/useExhaustiveDependencies: once, when the arrival's paint ends
  useEffect(() => {
    if (arrived || phase !== "still") return;
    setTypeShown(true);
    const done = setTimeout(() => {
      setArrived(true);
      onArrived?.();
    }, TITLE_IN_MS);
    return () => clearTimeout(done);
  }, [phase, arrived]);

  // Another design chosen: the cover fades back to paper, then the new one paints itself in. With reduced motion it
  // simply swaps.
  // biome-ignore lint/correctness/useExhaustiveDependencies: runs for each new design
  useEffect(() => {
    if (art.id === shown.id) {
      // Chosen again before the old one had gone to paper: it stays as it is.
      if (timer.current && phase === "paper") {
        clearTimeout(timer.current);
        timer.current = null;
        setPhase("still");
      }
      return;
    }
    if (timer.current) clearTimeout(timer.current);
    if (reducedMotion()) {
      setShown(art);
      setPhase("still");
      return;
    }
    setCut(phase === "paint");
    setPhase("paper");
    timer.current = setTimeout(() => {
      setShown(art);
      setPhase(art.anim && paint ? "paint" : "still");
    }, TO_PAPER_MS);
  }, [art.id]);
  useEffect(
    () => () => {
      if (timer.current) clearTimeout(timer.current);
    },
    [],
  );

  // Painting: play the clip from its first (white) frame; if it won't start, show the still cover instead.
  // biome-ignore lint/correctness/useExhaustiveDependencies: restarts for each newly shown design
  useEffect(() => {
    if (phase !== "paint") return;
    const clip = video.current;
    if (!clip) {
      setPhase("still");
      return;
    }
    const giveUp = setTimeout(() => setPhase("still"), CLIP_WAIT_MS);
    const started = () => clearTimeout(giveUp);
    clip.addEventListener("playing", started);
    const playing = clip.play?.();
    if (playing && typeof playing.catch === "function") playing.catch(() => setPhase("still"));
    return () => {
      clearTimeout(giveUp);
      clip.removeEventListener("playing", started);
    };
  }, [phase, shown]);

  // The clip over: it stays on its last frame, over the still, until the still has painted. Safari otherwise shows
  // the white cover for a frame or three between the two (QC 30251d0).
  const [lingering, setLingering] = useState(false);
  useEffect(() => {
    if (!lingering) return;
    if (phase !== "still") {
      setLingering(false);
      return;
    }
    let frame = 0;
    let gone = false;
    const still = front.current?.querySelector<HTMLImageElement>("img.book-art");
    const decoded = still?.decode ? still.decode().catch(() => undefined) : Promise.resolve();
    decoded.then(() => {
      if (gone) return;
      // Two frames: one for the still to be drawn, one for it to be on screen.
      frame = requestAnimationFrame(() => {
        frame = requestAnimationFrame(() => setLingering(false));
      });
    });
    return () => {
      gone = true;
      cancelAnimationFrame(frame);
    };
  }, [lingering, phase]);

  // ---------- The cover and the spine paint from the same frames ----------
  // The clip's frames are drawn onto the front and, as the art wraps round, onto the spine, in one loop so the two
  // never part. The front's canvas lies over the playing video (drawCoverFrame says why). The spine's stays on its
  // last frame, which is the still, until the book goes back to paper for another design.
  const coverClip = useRef<HTMLCanvasElement>(null);
  const spineClip = useRef<HTMLCanvasElement>(null);
  const [spinePainting, setSpinePainting] = useState(false);
  useEffect(() => {
    if (phase === "paint") setSpinePainting(true);
    else if (phase === "paper") setSpinePainting(false);
  }, [phase]);
  // biome-ignore lint/correctness/useExhaustiveDependencies: restarts for each newly shown design
  useEffect(() => {
    if (phase !== "paint") return;
    let frame = 0;
    const draw = () => {
      const clip = video.current;
      if (!clip || clip.readyState < 2) return;
      if (coverClip.current) drawCoverFrame(clip, coverClip.current);
      if (spineClip.current) drawSpineFrame(clip, spineClip.current);
    };
    const loop = () => {
      draw();
      frame = requestAnimationFrame(loop);
    };
    frame = requestAnimationFrame(loop);
    return () => {
      cancelAnimationFrame(frame);
      // The clip has ended (or given way): its last frame, so both end where the still takes over.
      draw();
    };
  }, [phase, shown]);

  // ---------- The title: a new one crossfades on the same cover ----------
  const [titles, setTitles] = useState([{ text: title, key: 0 }]);
  const fading = useRef(fadeTitle);
  fading.current = fadeTitle;
  useEffect(() => {
    setTitles((now) => {
      const last = now[now.length - 1];
      if (!last || last.text === title) return now;
      const next = { text: title, key: last.key + 1 };
      return fading.current ? [...now.slice(-1), next] : [next];
    });
    const settleTitles = setTimeout(() => setTitles((now) => now.slice(-1)), TITLE_SWAP_MS);
    return () => clearTimeout(settleTitles);
  }, [title]);

  // ---------- Moving between places: from the old box to the new, transform only ----------
  const lastBox = useRef<DOMRect | null>(null);
  const lastPlace = useRef(place);
  useLayoutEffect(() => {
    const box = slot.current?.getBoundingClientRect() ?? null;
    const element = mover.current;
    const before = lastBox.current;
    if (element && box && before && lastPlace.current !== place && box.width && !reducedMotion()) {
      const dx = before.left + before.width / 2 - (box.left + box.width / 2);
      const dy = before.top + before.height / 2 - (box.top + box.height / 2);
      const scale = before.width / box.width;
      element.style.transition = "none";
      element.style.transform = `translate(${dx}px, ${dy}px) scale(${scale})`;
      element.getBoundingClientRect();
      element.style.transition = `transform ${MOVE_MS}ms ${MOVE_EASE}`;
      element.style.transform = "";
    }
    lastPlace.current = place;
    lastBox.current = box;
  }, [place]);
  // The slot never moves itself, so its box is always where the book stands at rest.
  useEffect(() => {
    const measure = () => {
      lastBox.current = slot.current?.getBoundingClientRect() ?? lastBox.current;
    };
    window.addEventListener("resize", measure);
    window.addEventListener("scroll", measure, true);
    return () => {
      window.removeEventListener("resize", measure);
      window.removeEventListener("scroll", measure, true);
    };
  }, []);

  // ---------- Coming to rest, facing front, for the opening to take over ----------
  const resting = useRef<Promise<unknown> | null>(null);
  useImperativeHandle(ref, () => ({
    async settle() {
      const bob = float.current;
      const turn = book.current;
      if (!bob || !turn || !slot.current) return null;
      if (!resting.current) {
        if (!reducedMotion()) {
          // From wherever the float and turn are now, never from a jump to their start.
          const bobNow = getComputedStyle(bob).transform;
          const turnNow = getComputedStyle(turn).transform;
          slot.current.dataset.settle = "true";
          bob.style.transform = bobNow === "none" ? "" : bobNow;
          turn.style.transform = turnNow === "none" ? "" : turnNow;
          bob.getBoundingClientRect();
          bob.style.transition = `transform ${SETTLE_MS}ms ease-out`;
          turn.style.transition = `transform ${SETTLE_MS}ms ease-out`;
          bob.style.transform = "none";
          turn.style.transform = "none";
          resting.current = wait(SETTLE_MS);
        } else {
          slot.current.dataset.settle = "true";
          resting.current = Promise.resolve();
        }
      }
      await resting.current;
      return front.current?.getBoundingClientRect() ?? null;
    },
    release() {
      const bob = float.current;
      const turn = book.current;
      if (!resting.current || !bob || !turn || !slot.current) return;
      resting.current = null;
      // The arrival's rise must not play again once the settling's hold on it goes.
      turn.style.animation = "none";
      delete slot.current.dataset.settle;
      bob.style.transform = "";
      bob.style.transition = "";
      turn.style.transform = "";
    },
  }));

  const ink = coverInk(shown);
  return (
    <div
      ref={slot}
      className="b3"
      data-arrive={arriving || undefined}
      style={
        arriving && arriveAfter ? ({ "--arrive-after": `${arriveAfter}ms` } as CSSProperties) : undefined
      }
      data-phase={phase}
      data-cut={cut || undefined}
      data-type={typeShown ? undefined : "hidden"}
      aria-hidden="true"
    >
      <div ref={mover} className="b3-move">
        <div ref={float} className="b3-float">
          <div className="b3-scene">
            <div ref={book} className="b3-book">
              <span className="b3-face b3-back" />
              <span className="b3-face b3-top" />
              <span className="b3-face b3-edge" />
              <span className="b3-face b3-spine">
                <span className="b3-spine-art" style={{ backgroundImage: `url(${shown.cover})` }} />
                {spinePainting && shown.anim && <canvas ref={spineClip} className="b3-spine-clip" />}
              </span>
              <div ref={front} className="b3-face b3-front">
                <span className="book">
                  <span className="book-cover" style={ink}>
                    <ArtImage className="book-art" src={shown.cover} />
                    {(phase === "paint" || lingering) && shown.anim && (
                      <video
                        key={shown.id}
                        ref={video}
                        className="book-art b3-clip"
                        muted
                        playsInline
                        preload="auto"
                        disablePictureInPicture
                        tabIndex={-1}
                        onEnded={() => {
                          setLingering(true);
                          setPhase("still");
                        }}
                        onError={() => setPhase("still")}
                      >
                        {/* H.264 first: Safari on iPhone picks the WebM if listed first but can't decode its 4:4:4 VP9. */}
                        <source src={shown.anim.mp4} type="video/mp4" />
                        <source src={shown.anim.webm} type="video/webm" />
                      </video>
                    )}
                    {(phase === "paint" || lingering) && shown.anim && (
                      <canvas key={`frames-${shown.id}`} ref={coverClip} className="book-art b3-clip" />
                    )}
                    <span className="b3-titles">
                      {titles.map((item, index) => (
                        <span
                          key={item.key}
                          className="b3-lettering"
                          data-out={index < titles.length - 1 || undefined}
                        >
                          <CoverTitle title={item.text} />
                          <span className="book-author">{author}</span>
                        </span>
                      ))}
                    </span>
                  </span>
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
});

export { FLY_MS };
