/** A colour as OKLCH: lightness 0–1, chroma, hue in degrees (unbounded, so a hue can be written near another). */
export interface Oklch {
  l: number;
  c: number;
  h: number;
}

const linear = (channel: number) => {
  const v = channel / 255;
  return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
};

/** A "#rrggbb" (or "#rgb") colour in OKLCH (Björn Ottosson's OKLab, in polar form). Null for anything else. */
export function hexToOklch(hex: string): Oklch | null {
  const found = /^#([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(hex.trim())?.[1];
  if (!found) return null;
  const digits = found.length === 3 ? [...found].map((d) => d + d).join("") : found;
  const channel = (at: number) => linear(Number.parseInt(digits.slice(at, at + 2), 16));
  const [r, g, b] = [channel(0), channel(2), channel(4)];
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
  const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
  const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  const L = 0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s;
  const A = 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s;
  const B = 0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s;
  const h = (Math.atan2(B, A) * 180) / Math.PI;
  return { l: L, c: Math.hypot(A, B), h: h < 0 ? h + 360 : h };
}

/** `to`, with its hue written within 180° of `from`'s, so easing the numbers turns the short way round the wheel. A
 *  grey has no hue to speak of: from one, the colour keeps its own. */
export function nearHue(from: Oklch | null, to: Oklch): Oklch {
  if (!from || from.c < 0.02) return to;
  const turns = Math.round((from.h - to.h) / 360);
  return { ...to, h: to.h + turns * 360 };
}
