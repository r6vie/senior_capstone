import { fireEvent, render } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { BOOK_ARTS } from "../../ui/art/bookArt";
import { PaintingCover } from "./PaintingCover";

const watercolours = BOOK_ARTS.filter((art) => art.category === "watercolor");

function playing(): string {
  const source = document.querySelector("video.auth-paint source")?.getAttribute("src") ?? "";
  const art = watercolours.find((candidate) => candidate.loop?.webm === source);
  if (!art) throw new Error(`No watercolour loop plays: ${source}`);
  return art.id;
}

function finish() {
  fireEvent.ended(document.querySelector("video.auth-paint") as HTMLVideoElement);
}

afterEach(() => vi.unstubAllGlobals());

describe("PaintingCover", () => {
  it("has a loop for every watercolour and none for the others", () => {
    expect(watercolours).toHaveLength(10);
    for (const art of BOOK_ARTS) {
      if (art.category === "watercolor")
        expect(art.loop?.webm).toMatch(new RegExp(`${art.key}-loop.*\\.webm`));
      else expect(art.loop).toBeNull();
    }
  });

  it("paints all ten in turn without repeating, then a new round that doesn't open on the last", () => {
    render(<PaintingCover />);
    const round: string[] = [];
    for (let index = 0; index < 10; index++) {
      round.push(playing());
      finish();
    }
    expect(new Set(round).size).toBe(10);
    expect(playing()).not.toBe(round[9]);
  });

  it("plays muted and inline, with no controls", () => {
    render(<PaintingCover />);
    const video = document.querySelector("video.auth-paint") as HTMLVideoElement;
    expect(video.muted).toBe(true);
    expect(video.hasAttribute("playsinline")).toBe(true);
    expect(video.hasAttribute("controls")).toBe(false);
  });

  it("with reduced motion, shows one finished cover and plays nothing", () => {
    vi.stubGlobal("matchMedia", (query: string) => ({ matches: query.includes("reduce"), media: query }));
    render(<PaintingCover />);
    expect(document.querySelector("video")).toBeNull();
    const still = document.querySelector("img.auth-paint")?.getAttribute("src");
    expect(watercolours.map((art) => art.cover)).toContain(still);
  });
});
