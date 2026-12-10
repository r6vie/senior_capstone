import { type RefObject, useEffect, useRef, useState } from "react";
import { BOOK_ARTS, type BookArt } from "../../ui/art/bookArt";
import { drawCoverFrame, drawSpineFrame } from "../book/studio/spineFrame";
import { reducedMotion } from "../interview/librarian/pen";

// The blank book paints itself (Josef, 2026-11-23; board StartPaint): on the signed-out pages the white cover paints
// one watercolour in, rests, washes back to paper, and the next one comes to life. Every art with a loop, in a
// shuffled order with no repeats until each has played. One clip loads at a time, and the next is fetched once the
// current one is playing. Reduced motion, or no art with a loop: one finished cover,
// still.

const WATERCOLOURS = BOOK_ARTS.filter((art) => art.loop);
// The next clip starts loading a little into the current one, so it never competes with the page itself.
const PRELOAD_AFTER_MS = 4000;
// The longest the cover holds its last frame after the tab comes back, waiting for the clip to catch up.
const HOLD_AT_MOST_MS = 3000;

// The seconds of each 25 s loop when its paint behind the title is too dark for ink: then the title takes the cover's
// own light ink (`ink` in the art manifest), and the name, lower down where the horizon mixes dark and light, sits on
// a white knockout. Measured on set 2's loops (2026-12-05), 4 frames a second, the darkest 5% of the paint behind the
// title and the name: the seven covers listed have cream ink and paint too dark for ink; on the other 28, ink reads
// 4.9:1 or more for the title all the way through (ripple dips to 4.3:1, still well over the 3:1 a title this large
// needs) and 4.5:1 or more for the name (sprouts dips to 4.0:1 for two seconds as its soil paints in).
// The switches fall where the cover's own ink starts and stops reading better than ink. Around each, for about a
// second and a half as the dark sky lands and lifts, the title's ground is half dark and half paper, and neither
// colour reads well; switching at the crossover keeps that as short as it can be.
const DARK_PAINT_S: Record<string, [number, number]> = {
  mesa: [1.25, 21.25],
  city: [2, 21],
  prairie: [1.25, 21],
  "lighthouse-dusk": [1.25, 21],
  rain: [1.5, 20.75],
  stars: [1.25, 21.25],
  aurora: [1, 22],
};
// A still cover (reduced motion) is the loop at rest.
const AT_REST_S = 15;
// When each 25 s loop's paint is on the cover: it arrives in its first second and washes off from about 21 s. The
// floor under the book takes the cover's colour between the two (AuthUp).
const PAINTED_FROM_S = 1;
const PAINTED_UNTIL_S = 21.5;

/** The title's colour (null: ink), and whether the name needs its knockout. */
export type CoverInks = { title: string | null; knockout: boolean };

/** A finished cover with no loop to measure: the title in the cover's own ink, chosen for its finished paint, and the
 *  name, set in the UI's ink, on a knockout where that ink is light (cream on a dark sky). */
function stillInks(art: BookArt): CoverInks {
  return { title: art.ink, knockout: isLight(art.ink) };
}

/** Whether a "#rrggbb" art ink is a light one. */
function isLight(hex: string): boolean {
  const [r, g, b] = [1, 3, 5].map((at) => Number.parseInt(hex.slice(at, at + 2), 16) / 255) as [
    number,
    number,
    number,
  ];
  return 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.5;
}

function inksAt(art: BookArt, time: number): CoverInks {
  const dark = DARK_PAINT_S[art.key];
  const inside = Boolean(dark && time >= dark[0] && time < dark[1]);
  return { title: inside ? art.ink : null, knockout: inside };
}

function restingInks(art: BookArt): CoverInks {
  return art.loop ? inksAt(art, AT_REST_S) : stillInks(art);
}

function shuffled(arts: BookArt[], notFirst?: BookArt): BookArt[] {
  const order = [...arts];
  for (let index = order.length - 1; index > 0; index--) {
    const other = Math.floor(Math.random() * (index + 1));
    [order[index], order[other]] = [order[other] as BookArt, order[index] as BookArt];
  }
  // A new round never opens on the cover that just played.
  if (notFirst && order.length > 1 && order[0]?.id === notFirst.id) order.push(order.shift() as BookArt);
  return order;
}

function Sources({ art }: { art: BookArt }) {
  if (!art.loop) return null;
  return (
    <>
      {/* H.264 first: Safari on iPhone picks the WebM if listed first but can't decode its 4:4:4 VP9. */}
      <source src={art.loop.mp4} type="video/mp4" />
      <source src={art.loop.webm} type="video/webm" />
    </>
  );
}

/** `onInk`: how the title and the name should be set over the paint now. `onPaint`: the watercolour on the cover now,
 *  or null while it is paper. `spine`: the book's spine, painted from the same picture or frame as the cover. */
export function PaintingCover({
  onInk,
  onPaint,
  spine,
}: {
  onInk?: (inks: CoverInks) => void;
  onPaint?: (art: BookArt | null) => void;
  spine?: RefObject<HTMLCanvasElement | null>;
}) {
  // With no loops at all, the book shows a finished cover, as with reduced motion.
  const [still] = useState(() => reducedMotion() || WATERCOLOURS.length === 0);
  // The cover shown still when there are no loops to play.
  const [resting] = useState(() => BOOK_ARTS[Math.floor(Math.random() * BOOK_ARTS.length)]);
  // The browser refused to play (some phones block autoplay): show the finished cover instead of blank paper.
  const [refused, setRefused] = useState(false);
  // This round, and the one after it, already shuffled so its first clip can be fetched ahead too.
  const [rounds, setRounds] = useState(() => {
    const first = shuffled(WATERCOLOURS);
    return { now: first, after: shuffled(WATERCOLOURS, first[first.length - 1]) };
  });
  const order = rounds.now;
  const [at, setAt] = useState(0);
  const [preload, setPreload] = useState(false);
  const video = useRef<HTMLVideoElement>(null);
  // The clip's frames as the cover shows them, over the video (drawCoverFrame says why).
  const frames = useRef<HTMLCanvasElement>(null);
  // The frame on the cover as the tab was left, held over the clip on return (see below).
  const hold = useRef<HTMLCanvasElement>(null);
  const holding = useRef<{ clip: HTMLVideoElement; time: number } | null>(null);
  const current = WATERCOLOURS.length ? order[at] : resting;
  const next = at + 1 < order.length ? order[at + 1] : rounds.after[0];

  // A still cover keeps the ink of its finished paint; a playing one changes it as the paint arrives and washes off.
  // biome-ignore lint/correctness/useExhaustiveDependencies: for each cover
  useEffect(() => {
    onInk?.((still || refused) && current ? restingInks(current) : { title: null, knockout: false });
    onPaint?.((still || refused) && current ? current : null);
  }, [current, still, refused]);
  const timed = (time: number) => {
    if (!current) return;
    onInk?.(inksAt(current, time));
    onPaint?.(time >= PAINTED_FROM_S && time < PAINTED_UNTIL_S ? current : null);
  };

  // Muted video may autoplay; if the browser refuses anyway, the paper stays blank rather than showing controls.
  // biome-ignore lint/correctness/useExhaustiveDependencies: restarts for each cover
  useEffect(() => {
    if (still || refused) return;
    setPreload(false);
    const element = video.current;
    // iOS allows autoplay only for muted video, and checks the element itself, so set it before playing.
    if (element) {
      element.muted = true;
      element.defaultMuted = true;
    }
    element?.play?.()?.catch((error: unknown) => {
      if (error instanceof DOMException && error.name === "NotAllowedError") setRefused(true);
    });
    const timer = setTimeout(() => setPreload(true), PRELOAD_AFTER_MS);
    return () => clearTimeout(timer);
  }, [at, order, still, refused]);

  // Leaving the tab: a browser may drop a hidden video's picture, and the H.264 clips have a keyframe only every 20s
  // or so, so on return the cover showed paper (or the clip's white first frame) until the decoder caught up, then
  // jumped to the paint. So the frame on the cover as the tab is left is drawn over the clip, and lifted only once the
  // clip shows a frame from where it was (or a new clip has begun, from paper as each does).
  // biome-ignore lint/correctness/useExhaustiveDependencies: for each clip
  useEffect(() => {
    if (still || refused) return;
    const canvas = hold.current;
    if (!canvas) return;
    let timer = 0;
    const release = () => {
      holding.current = null;
      delete canvas.dataset.on;
      clearTimeout(timer);
    };
    const visibility = () => {
      const clip = video.current;
      if (!clip) return;
      if (document.visibilityState === "hidden") {
        // Left again before the clip caught up: the frame already held is still the right one.
        clearTimeout(timer);
        // Sized from the clip: the held canvas has no box until it shows.
        if (holding.current || clip.readyState < 2 || !clip.clientWidth) return;
        const ratio = window.devicePixelRatio || 1;
        canvas.width = Math.round(clip.clientWidth * ratio);
        canvas.height = Math.round(clip.clientHeight * ratio);
        canvas.getContext("2d")?.drawImage(clip, 0, 0, canvas.width, canvas.height);
        holding.current = { clip, time: clip.currentTime };
        canvas.dataset.on = "";
        return;
      }
      const held = holding.current;
      if (!held) return;
      if (held.clip !== clip) return release();
      if (clip.paused && !clip.ended) clip.play?.()?.catch(() => {});
      // However it goes, the hold never outstays a few seconds.
      timer = window.setTimeout(release, HOLD_AT_MOST_MS);
      // A frame from where it was, and the next one too: the first callback can still be for a picture from before
      // the tab came back, which the browser may be about to drop.
      const shows = (time: number) => time >= held.time - 0.1 && time < held.time + 3;
      if (typeof clip.requestVideoFrameCallback === "function") {
        let good = 0;
        const watch: VideoFrameRequestCallback = (_now, frame) => {
          if (holding.current !== held) return;
          good = shows(frame.mediaTime) ? good + 1 : 0;
          if (good >= 2 && clip.readyState >= 2) release();
          else clip.requestVideoFrameCallback(watch);
        };
        clip.requestVideoFrameCallback(watch);
      } else {
        // No frame callback: wait for time to move on past the held frame, then a paint.
        const moved = () => {
          if (holding.current !== held) return clip.removeEventListener("timeupdate", moved);
          if (clip.currentTime < held.time + 0.25) return;
          clip.removeEventListener("timeupdate", moved);
          requestAnimationFrame(release);
        };
        clip.addEventListener("timeupdate", moved);
      }
    };
    document.addEventListener("visibilitychange", visibility);
    return () => {
      document.removeEventListener("visibilitychange", visibility);
      release();
    };
  }, [at, order, still, refused]);

  // The art wraps round the spine (Josef's rule, as on the reveal's book): the spine shows the left strip of the very
  // frame on the cover, so the paint arrives and washes off across both at once. One loop draws both from the clip; a
  // new frame or a new size redraws them.
  // biome-ignore lint/correctness/useExhaustiveDependencies: restarts for each cover
  useEffect(() => {
    if (!current) return;
    if (still || refused) {
      const canvas = spine?.current;
      if (!canvas) return;
      const picture = new Image();
      const draw = () => picture.complete && picture.naturalWidth && drawSpineFrame(picture, canvas);
      picture.onload = draw;
      picture.src = current.cover;
      const resized = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(draw);
      resized?.observe(canvas);
      return () => resized?.disconnect();
    }
    let frame = 0;
    let drawn = { time: -1, width: 0, height: 0 };
    const loop = () => {
      const clip = video.current;
      const front = frames.current;
      // While the held frame covers the clip, both keep what they had.
      if (clip && front && clip.readyState >= 2 && !holding.current) {
        const now = { time: clip.currentTime, width: front.clientWidth, height: front.clientHeight };
        if (now.time !== drawn.time || now.width !== drawn.width || now.height !== drawn.height) {
          drawCoverFrame(clip, front);
          if (spine?.current) drawSpineFrame(clip, spine.current);
          drawn = now;
        }
      }
      frame = requestAnimationFrame(loop);
    };
    frame = requestAnimationFrame(loop);
    return () => cancelAnimationFrame(frame);
  }, [current, still, refused]);

  if (!current) return null;
  if (still || refused) return <img className="auth-paint" src={current.cover} alt="" draggable={false} />;

  return (
    <>
      <video
        key={current.id}
        ref={video}
        className="auth-paint"
        draggable={false}
        muted
        playsInline
        autoPlay
        preload="auto"
        disablePictureInPicture
        tabIndex={-1}
        onTimeUpdate={(event) => timed(event.currentTarget.currentTime)}
        onEnded={() => {
          if (at + 1 < order.length) setAt(at + 1);
          else {
            setRounds(({ after }) => ({
              now: after,
              after: shuffled(WATERCOLOURS, after[after.length - 1]),
            }));
            setAt(0);
          }
        }}
      >
        <Sources art={current} />
      </video>
      <canvas key={`frames-${current.id}`} ref={frames} className="auth-paint" />
      <canvas ref={hold} className="auth-paint auth-paint-hold" />
      {preload && next && (
        // Fetches the next clip ahead, out of sight, so the next cover starts the moment this one ends.
        <video
          key={`next-${next.id}`}
          className="auth-paint-next"
          draggable={false}
          muted
          playsInline
          preload="auto"
          tabIndex={-1}
        >
          <Sources art={next} />
        </video>
      )}
    </>
  );
}
