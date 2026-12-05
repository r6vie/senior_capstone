import { describe, expect, it } from "vitest";
import { artFor, BOOK_ARTS, coverInk } from "./bookArt";

describe("book art", () => {
  it("has the 35 watercolours of set 2 and nothing else, each named by its key", () => {
    expect(BOOK_ARTS).toHaveLength(35);
    expect(new Set(BOOK_ARTS.map((art) => art.id)).size).toBe(BOOK_ARTS.length);
    for (const art of BOOK_ARTS) expect(art.id).toBe(`watercolor/${art.key}`);
    expect(BOOK_ARTS.map((art) => art.id)).toContain("watercolor/mountain-lake");
    for (const art of BOOK_ARTS) {
      expect(art.cover).not.toBe("");
      expect(art.page).not.toBe("");
    }
  });

  it("gives a book the same art every time, and reaches every art", () => {
    expect(artFor("book-1")).toBe(artFor("book-1"));
    const seen = new Set<string>();
    for (let index = 0; index < 2000; index++) seen.add(artFor(`book-${index}`).id);
    expect(seen.size).toBe(BOOK_ARTS.length);
  });

  it("gives every cover its own quick clip and loop, in both formats", () => {
    for (const art of BOOK_ARTS) {
      expect(art.anim?.webm).toMatch(new RegExp(`${art.key}-quick.*\\.webm`));
      expect(art.anim?.mp4).toMatch(new RegExp(`${art.key}-quick.*\\.mp4`));
      expect(art.loop?.webm).toMatch(new RegExp(`${art.key}-loop.*\\.webm`));
      expect(art.loop?.mp4).toMatch(new RegExp(`${art.key}-loop.*\\.mp4`));
    }
  });

  it("sets every name on the paint, with no knockout", () => {
    for (const art of BOOK_ARTS) expect(coverInk(art)).toMatchObject({ "--art-knockout": "transparent" });
  });

  it("uses the design an author chose, and the id's own art when there is none or it's unknown", () => {
    const chosen = BOOK_ARTS.find((art) => art.id !== artFor("nora-book").id);
    expect(artFor("nora-book", chosen?.id)).toBe(chosen);
    expect(artFor("nora-book", null)).toBe(artFor("nora-book"));
    expect(artFor("nora-book", "mosaic/nowhere")).toBe(artFor("nora-book"));
    expect(artFor("nora-book", "strata/lake")).toBe(artFor("nora-book"));
  });
});
