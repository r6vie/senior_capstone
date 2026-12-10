import { useEffect, useRef } from "react";

// The dictation waveform (DictateInline2, Josef 2026-12-08: "a set number of dots in each column, not smooth peaks and
// half cut dots"). Columns of whole screentone dots on a 6px grid, each column an odd count (1, 3, 5, 7…) stacked on
// the centre line; a new column enters at the right every 60ms with the microphone's loudness, and the ends fade by
// whole columns. No dot is ever clipped, scaled or masked.

const PITCH = 6;
const DOT = 3.2;
const STEP_MS = 60;
/** The outer share of columns, each side, that steps down to nothing. */
const FADE = 0.14;

/** The most dots a column can hold in this height: odd, and every one whole. */
export function maxDots(height: number): number {
  let count = 1;
  while ((count + 1) * PITCH + DOT <= height) count += 2;
  return count;
}

/** A loudness (RMS of the samples, 0 to 1) as a column's dot count: 1 in silence, the most at a raised voice. */
export function dotsFor(rms: number, most: number): number {
  const db = 20 * Math.log10(Math.max(rms, 1e-5));
  const level = Math.min(1, Math.max(0, (db + 50) / 38));
  const pairs = Math.round((level * (most - 1)) / 2);
  return 1 + 2 * pairs;
}

/** How strongly column `index` of `count` is drawn: whole columns fade to 0 at both ends. */
export function columnOpacity(index: number, count: number): number {
  const edge = Math.max(1, Math.round(count * FADE));
  const fromEnd = Math.min(index, count - 1 - index);
  return fromEnd >= edge ? 1 : fromEnd / edge;
}

/** The microphone's loudness while it's open, from its own stream. Null where it can't be had: the line stays flat. */
async function openLevel(): Promise<{ read(): number; close(): void } | null> {
  const devices = typeof navigator === "undefined" ? undefined : navigator.mediaDevices;
  const Context =
    typeof window === "undefined"
      ? undefined
      : (window.AudioContext ??
        (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext);
  if (!devices?.getUserMedia || !Context) return null;
  try {
    const stream = await devices.getUserMedia({ audio: true });
    const context = new Context();
    // Made after an await, so Safari may start it suspended: it's the Speak press that allows it to run.
    void context.resume().catch(() => undefined);
    const analyser = context.createAnalyser();
    analyser.fftSize = 1024;
    context.createMediaStreamSource(stream).connect(analyser);
    const samples = new Float32Array(analyser.fftSize);
    return {
      read() {
        analyser.getFloatTimeDomainData(samples);
        let sum = 0;
        for (const sample of samples) sum += sample * sample;
        return Math.sqrt(sum / samples.length);
      },
      close() {
        for (const track of stream.getTracks()) track.stop();
        void context.close().catch(() => undefined);
      },
    };
  } catch {
    return null;
  }
}

export function Waveform() {
  const canvas = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const element = canvas.current;
    if (!element) return;
    const still = typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
    let columns: number[] = [];
    let most = 1;
    let live = true;
    let level: Awaited<ReturnType<typeof openLevel>> = null;

    const draw = () => {
      const paint = element.getContext("2d");
      if (!paint) return;
      const width = element.clientWidth;
      const height = element.clientHeight;
      const scale = window.devicePixelRatio || 1;
      if (element.width !== Math.round(width * scale) || element.height !== Math.round(height * scale)) {
        element.width = Math.round(width * scale);
        element.height = Math.round(height * scale);
      }
      paint.setTransform(scale, 0, 0, scale, 0, 0);
      paint.clearRect(0, 0, width, height);
      const count = Math.max(0, Math.floor((width + PITCH - DOT) / PITCH));
      most = maxDots(height);
      if (columns.length !== count)
        columns = [...Array(Math.max(0, count - columns.length)).fill(1), ...columns].slice(-count);
      // Whole columns, centred in the width; dots on the centre line and 6px either side of it.
      const left = (width - ((count - 1) * PITCH + DOT)) / 2 + DOT / 2;
      const middle = height / 2;
      paint.fillStyle = getComputedStyle(element).color;
      for (const [index, dots] of columns.entries()) {
        paint.globalAlpha = columnOpacity(index, count);
        if (!paint.globalAlpha) continue;
        const shown = Math.min(dots, most);
        for (let dot = 0; dot < shown; dot++) {
          paint.beginPath();
          paint.arc(left + index * PITCH, middle + (dot - (shown - 1) / 2) * PITCH, DOT / 2, 0, Math.PI * 2);
          paint.fill();
        }
      }
      paint.globalAlpha = 1;
    };

    draw();
    const resized = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(draw);
    resized?.observe(element);
    // Reduced motion: no scrolling, and so no need to listen; the dotted line stays still.
    if (still) return () => resized?.disconnect();

    void openLevel().then((opened) => {
      if (live) level = opened;
      else opened?.close();
    });
    const timer = setInterval(() => {
      const dots = level ? dotsFor(level.read(), most) : 1;
      columns = [...columns.slice(1), dots];
      draw();
    }, STEP_MS);
    return () => {
      live = false;
      clearInterval(timer);
      resized?.disconnect();
      level?.close();
    };
  }, []);

  // A canvas isn't focusable; the listening state is announced by the microphone and its status line.
  // biome-ignore lint/a11y/noAriaHiddenOnFocusable: a canvas without tabindex takes no focus
  return <canvas ref={canvas} className="iv-wave" aria-hidden="true" />;
}
