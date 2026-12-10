/** Draws a book's spine strip from its cover's picture or the clip's current frame, as `.b3-spine-art` places the
 *  still (Book3D.css): the painting at 384 x 560 (x --k), 32 cut from its top, its left strip on the spine. The
 *  canvas is as tall as the book, which gives --k. */
export function drawSpineFrame(source: CanvasImageSource, canvas: HTMLCanvasElement) {
  const ratio = window.devicePixelRatio || 1;
  const width = Math.round(canvas.clientWidth * ratio);
  const height = Math.round(canvas.clientHeight * ratio);
  if (!width || !height) return;
  if (canvas.width !== width || canvas.height !== height) {
    canvas.width = width;
    canvas.height = height;
  }
  const k = (canvas.clientHeight / 496) * ratio;
  canvas.getContext("2d")?.drawImage(source, 0, -32 * k, 384 * k, 560 * k);
}

/** Draws a clip's current frame onto its cover's canvas, filling it as the video would (object-fit: cover). WebKit
 *  doesn't repaint a playing video inside a 3D-turned face: the cover stayed paper until the clip ended, while the
 *  spine, drawn on a canvas, painted in (Josef and QC, 2026-12-10). */
export function drawCoverFrame(clip: HTMLVideoElement, canvas: HTMLCanvasElement) {
  const ratio = window.devicePixelRatio || 1;
  const width = Math.round(canvas.clientWidth * ratio);
  const height = Math.round(canvas.clientHeight * ratio);
  if (!width || !height || !clip.videoWidth) return;
  if (canvas.width !== width || canvas.height !== height) {
    canvas.width = width;
    canvas.height = height;
  }
  const scale = Math.max(width / clip.videoWidth, height / clip.videoHeight);
  const drawn = { width: clip.videoWidth * scale, height: clip.videoHeight * scale };
  canvas
    .getContext("2d")
    ?.drawImage(clip, (width - drawn.width) / 2, (height - drawn.height) / 2, drawn.width, drawn.height);
}
