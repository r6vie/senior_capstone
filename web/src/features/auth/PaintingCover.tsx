import { useEffect, useRef, useState } from "react";
import { BOOK_ARTS, type BookArt } from "../../ui/art/bookArt";
import { reducedMotion } from "../interview/librarian/pen";

// The blank book paints itself (Josef, 2026-11-23; board StartPaint): on the signed-out pages the white cover paints
// one watercolour in, rests, washes back to paper, and the next one comes to life. All ten, in a shuffled order with
// no repeats until each has played; only watercolour animates here. One clip loads at a time, and the next is
// fetched once the current one is playing. Reduced motion: one finished cover, still.

const WATERCOLOURS = BOOK_ARTS.filter((art) => art.category === "watercolor" && art.loop);
// The next clip starts loading a little into the current one, so it never competes with the page itself.
const PRELOAD_AFTER_MS = 4000;

// The name on the cover takes the cover's own ink where its paint is dark (mesa, city, lighthouse at dusk: a light
// ink in the manifest), and stays in ink over the others, which hold 4.5:1 or more in ink all the way through. Measured
// on every loop's frames where the name sits: the dark sky lands about 1 s in and washes off by about 21 s.
const INKED_FROM_S = 1;
const INKED_UNTIL_S = 21;

/** The cover's ink, if the name should take it over this cover's paint. */
function lightInk(art: BookArt): string | null {
  const hex = art.ink.replace("#", "");
  if (hex.length !== 6) return null;
  const [r, g, b] = [0, 2, 4].map((at) => Number.parseInt(hex.slice(at, at + 2), 16) / 255) as [
    number,
    number,
    number,
  ];
  return 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.5 ? art.ink : null;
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
      <source src={art.loop.webm} type="video/webm" />
      <source src={art.loop.mp4} type="video/mp4" />
    </>
  );
}

/** `onInk`: the colour the name should take now (the cover's own light ink over dark paint), or null for ink. */
export function PaintingCover({ onInk }: { onInk?: (ink: string | null) => void }) {
  const [still] = useState(reducedMotion);
  // This round, and the one after it, already shuffled so its first clip can be fetched ahead too.
  const [rounds, setRounds] = useState(() => {
    const first = shuffled(WATERCOLOURS);
    return { now: first, after: shuffled(WATERCOLOURS, first[first.length - 1]) };
  });
  const order = rounds.now;
  const [at, setAt] = useState(0);
  const [preload, setPreload] = useState(false);
  const video = useRef<HTMLVideoElement>(null);
  const current = order[at];
  const next = at + 1 < order.length ? order[at + 1] : rounds.after[0];

  // A still cover keeps the ink of its finished paint; a playing one changes it as the paint arrives and washes off.
  // biome-ignore lint/correctness/useExhaustiveDependencies: for each cover
  useEffect(() => {
    onInk?.(still && current ? lightInk(current) : null);
  }, [current, still]);
  const timed = (time: number) => {
    if (!current) return;
    const ink = lightInk(current);
    onInk?.(ink && time >= INKED_FROM_S && time < INKED_UNTIL_S ? ink : null);
  };

  // Muted video may autoplay; if the browser refuses anyway, the paper stays blank rather than showing controls.
  // biome-ignore lint/correctness/useExhaustiveDependencies: restarts for each cover
  useEffect(() => {
    if (still) return;
    setPreload(false);
    video.current?.play?.()?.catch(() => undefined);
    const timer = setTimeout(() => setPreload(true), PRELOAD_AFTER_MS);
    return () => clearTimeout(timer);
  }, [at, order, still]);

  if (!current) return null;
  if (still) return <img className="auth-paint" src={current.cover} alt="" />;

  return (
    <>
      <video
        key={current.id}
        ref={video}
        className="auth-paint"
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
      {preload && next && (
        // Fetches the next clip ahead, out of sight, so the next cover starts the moment this one ends.
        <video
          key={`next-${next.id}`}
          className="auth-paint-next"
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
