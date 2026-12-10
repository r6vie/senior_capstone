import { describe, expect, it } from "vitest";
import { parseEvents } from "./stream";

describe("parseEvents", () => {
  it("reads complete events and keeps the unfinished one for the next chunk", () => {
    const { events, rest } = parseEvents(
      'event: words\ndata: {"book_ids":["a"]}\n\nevent: decision\ndata: {"decision":"pick"}\n\nevent: pi',
    );
    expect(events).toEqual([
      { event: "words", data: { book_ids: ["a"] } },
      { event: "decision", data: { decision: "pick" } },
    ]);
    expect(rest).toBe("event: pi");
  });

  it("accepts CRLF line ends and skips what isn't JSON", () => {
    const { events } = parseEvents(
      'event: done\r\ndata: {"decision":"nothing"}\r\n\r\ndata: oops\n\n: ping\n\n',
    );
    expect(events).toEqual([{ event: "done", data: { decision: "nothing" } }]);
  });
});
