import { act, fireEvent, render } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { BOOK_ARTS, type BookArt } from "../../ui/art/bookArt";
import type { CoverInks } from "./PaintingCover";

// Set 2's loops come later, so the real arts have none yet. The playing tests give ten of them loops, as set 1 had.
const SET_1 = [
  "mesa",
  "hills",
  "lake",
  "winter",
  "city",
  "blossom",
  "autumn",
  "beach",
  "lighthouse-day",
  "lighthouse-dusk",
];
const looping: BookArt[] = BOOK_ARTS.map((art) =>
  SET_1.includes(art.key)
    ? { ...art, loop: { mp4: `/anim/${art.key}-loop.mp4`, webm: `/anim/${art.key}-loop.webm` } }
    : art,
);
const watercolours = looping.filter((art) => art.loop);

async function paintingCover(arts: BookArt[]) {
  vi.resetModules();
  vi.doMock("../../ui/art/bookArt", () => ({ BOOK_ARTS: arts }));
  return (await import("./PaintingCover")).PaintingCover;
}

function playing(): string {
  const source = document.querySelector("video.auth-paint source")?.getAttribute("src") ?? "";
  const art = watercolours.find((candidate) => candidate.loop?.mp4 === source);
  if (!art) throw new Error(`No watercolour loop plays: ${source}`);
  return art.id;
}

function finish() {
  fireEvent.ended(document.querySelector("video.auth-paint") as HTMLVideoElement);
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.doUnmock("../../ui/art/bookArt");
});

describe("PaintingCover, before set 2's loops arrive", () => {
  it("shows one finished cover and plays nothing", async () => {
    const PaintingCover = await paintingCover(BOOK_ARTS);
    render(<PaintingCover />);
    expect(document.querySelector("video")).toBeNull();
    const still = document.querySelector("img.auth-paint")?.getAttribute("src");
    expect(BOOK_ARTS.map((art) => art.cover)).toContain(still);
  });

  it("sets the title in the cover's own ink, and the name on a knockout only where that ink is light", async () => {
    const PaintingCover = await paintingCover(BOOK_ARTS);
    const inks: CoverInks[] = [];
    render(<PaintingCover onInk={(next) => inks.push(next)} />);
    const still = document.querySelector("img.auth-paint")?.getAttribute("src");
    const art = BOOK_ARTS.find((candidate) => candidate.cover === still) as BookArt;
    expect(inks.at(-1)).toEqual({ title: art.ink, knockout: art.ink.toLowerCase() === "#f6efe0" });
  });
});

describe("PaintingCover, with loops", () => {
  it("plays every art that has a loop, and only those", async () => {
    const PaintingCover = await paintingCover(looping);
    render(<PaintingCover />);
    const round: string[] = [];
    for (let index = 0; index < 10; index++) {
      round.push(playing());
      finish();
    }
    expect(new Set(round)).toEqual(new Set(watercolours.map((art) => art.id)));
    // A new round doesn't open on the cover that just played.
    expect(playing()).not.toBe(round[9]);
  });

  it("plays muted and inline, with no controls", async () => {
    const PaintingCover = await paintingCover(looping);
    render(<PaintingCover />);
    const video = document.querySelector("video.auth-paint") as HTMLVideoElement;
    expect(video.muted).toBe(true);
    expect(video.hasAttribute("playsinline")).toBe(true);
    expect(video.hasAttribute("controls")).toBe(false);
  });

  it("shows the finished cover if the browser refuses to autoplay, instead of blank paper", async () => {
    vi.spyOn(HTMLMediaElement.prototype, "play").mockRejectedValue(
      new DOMException("blocked", "NotAllowedError"),
    );
    const PaintingCover = await paintingCover(looping);
    render(<PaintingCover />);
    await act(async () => {});
    expect(document.querySelector("video.auth-paint")).toBeNull();
    const still = document.querySelector("img.auth-paint")?.getAttribute("src");
    expect(watercolours.map((art) => art.cover)).toContain(still);
    vi.restoreAllMocks();
  });

  it("with reduced motion, shows one finished cover and plays nothing", async () => {
    vi.stubGlobal("matchMedia", (query: string) => ({ matches: query.includes("reduce"), media: query }));
    const PaintingCover = await paintingCover(looping);
    render(<PaintingCover />);
    expect(document.querySelector("video")).toBeNull();
    const still = document.querySelector("img.auth-paint")?.getAttribute("src");
    expect(watercolours.map((art) => art.cover)).toContain(still);
  });

  it("over a dark cover's paint, sets the title in its own light ink and the name on a knockout", async () => {
    const PaintingCover = await paintingCover(looping);
    const inks: CoverInks[] = [];
    render(<PaintingCover onInk={(next) => inks.push(next)} />);
    const dark = ["watercolor/mesa", "watercolor/city", "watercolor/lighthouse-dusk"];
    for (let index = 0; index < 10; index++) {
      const id = playing();
      const art = watercolours.find((candidate) => candidate.id === id);
      const video = document.querySelector("video.auth-paint") as HTMLVideoElement;
      for (const [time, painted] of [
        [0.5, false],
        [10, true],
        [22, false],
      ] as const) {
        Object.defineProperty(video, "currentTime", { value: time, configurable: true });
        fireEvent.timeUpdate(video);
        const on = painted && dark.includes(id);
        expect(inks.at(-1)).toEqual({ title: on ? art?.ink : null, knockout: on });
      }
      finish();
    }
  });

  it("with reduced motion, sets the still cover as the loop at rest", async () => {
    vi.stubGlobal("matchMedia", (query: string) => ({ matches: query.includes("reduce"), media: query }));
    const PaintingCover = await paintingCover(looping);
    const inks: CoverInks[] = [];
    render(<PaintingCover onInk={(next) => inks.push(next)} />);
    const still = document.querySelector("img.auth-paint")?.getAttribute("src");
    const art = watercolours.find((candidate) => candidate.cover === still);
    const dark = ["mesa", "city", "lighthouse-dusk"].includes(art?.key ?? "");
    expect(inks.at(-1)).toEqual({ title: dark ? art?.ink : null, knockout: dark });
  });
});
