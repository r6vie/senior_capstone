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

export function PaintingCover() {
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
