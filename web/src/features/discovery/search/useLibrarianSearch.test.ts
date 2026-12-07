import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { StreamEvent } from "../../../api/stream";
import { ASK_AFTER_MS, useLibrarianSearch } from "./useLibrarianSearch";

type Ask = (
  path: string,
  body: unknown,
  onEvent: (event: StreamEvent) => void,
  signal?: AbortSignal,
) => Promise<void>;

/** A Librarian that answers each request with `script`, unless it is aborted first. */
function librarian(script: StreamEvent[]) {
  const calls: { body: unknown; signal?: AbortSignal }[] = [];
  const ask = vi.fn<Ask>(async (_path, body, onEvent, signal) => {
    calls.push({ body, signal });
    for (const event of script) {
      await Promise.resolve();
      if (signal?.aborted) throw new DOMException("Aborted", "AbortError");
      onEvent(event);
    }
  });
  return { ask, calls };
}

const pick = (book_id: string) => ({
  event: "pick",
  data: {
    book_id,
    chapter_id: "c1",
    chapter_title: "Night shifts",
    sentence: "It was 2 a.m.",
    why: "She did it.",
  },
});

beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());

async function settle() {
  await act(async () => {
    await vi.runOnlyPendingTimersAsync();
  });
}

describe("useLibrarianSearch", () => {
  it("re-ranks on every key and asks only once typing pauses", async () => {
    const words = vi.fn(async (need: string) => [need]);
    const { ask } = librarian([
      { event: "decision", data: { decision: "pick" } },
      pick("b1"),
      { event: "done", data: { decision: "pick" } },
    ]);
    const { result } = renderHook(() => useLibrarianSearch({ ask, words }));

    act(() => result.current.setText("nig"));
    act(() => result.current.setText("night"));
    await act(async () => {
      await vi.advanceTimersByTimeAsync(100);
    });
    expect(words).toHaveBeenLastCalledWith("night", expect.anything());
    expect(result.current.matched).toEqual(["night"]);
    expect(ask).not.toHaveBeenCalled();

    await act(async () => {
      await vi.advanceTimersByTimeAsync(ASK_AFTER_MS);
    });
    expect(ask).toHaveBeenCalledTimes(1);
    expect(ask.mock.calls[0]?.[1]).toEqual({ need: "night" });
    await settle();
    expect(result.current.phase).toBe("answer");
    expect(result.current.picks.map((p) => p.book_id)).toEqual(["b1"]);
  });

  it("stops the Librarian when typing starts again", async () => {
    const { ask, calls } = librarian([pick("b1")]);
    const { result } = renderHook(() => useLibrarianSearch({ ask, words: async () => [] }));
    act(() => result.current.setText("night shifts"));
    act(() => result.current.submit());
    expect(result.current.phase).toBe("reading");
    act(() => result.current.setText("night shift"));
    expect(calls[0]?.signal?.aborted).toBe(true);
    expect(result.current.phase).toBe("typing");
    expect(result.current.picks).toEqual([]);
  });

  it("keeps at most three picks and no duplicates", async () => {
    const { ask } = librarian([
      pick("a"),
      pick("a"),
      pick("b"),
      pick("c"),
      pick("d"),
      { event: "done", data: { decision: "pick" } },
    ]);
    const { result } = renderHook(() => useLibrarianSearch({ ask, words: async () => [] }));
    act(() => result.current.setText("anything at all"));
    act(() => result.current.submit());
    await settle();
    expect(result.current.picks.map((p) => p.book_id)).toEqual(["a", "b", "c"]);
  });

  it("turns an answer into a token and asks again with it; removing the token asks without it", async () => {
    const question = { question: "Which part?", options: [{ label: "The start", book_ids: ["b2"] }] };
    const { ask } = librarian([
      { event: "question", data: question },
      { event: "done", data: { decision: "ask" } },
    ]);
    const { result } = renderHook(() => useLibrarianSearch({ ask, words: async () => [] }));
    act(() => result.current.setText("changing careers"));
    act(() => result.current.submit());
    await settle();
    expect(result.current.phase).toBe("question");

    act(() => result.current.answer("The start", ["b2"]));
    expect(result.current.tokens).toEqual([{ question: "Which part?", reply: "The start", bookIds: ["b2"] }]);
    expect(result.current.favoured).toEqual(["b2"]);
    expect(ask.mock.calls[1]?.[1]).toEqual({
      need: "changing careers",
      question: "Which part?",
      reply: "The start",
    });

    act(() => result.current.removeToken(0));
    expect(result.current.tokens).toEqual([]);
    expect(result.current.favoured).toEqual([]);
    expect(ask.mock.calls[2]?.[1]).toEqual({ need: "changing careers" });
  });

  it("says nothing fits when the Librarian fails or finds nothing", async () => {
    const failing = vi.fn<Ask>(async () => {
      throw new Error("down");
    });
    const { result } = renderHook(() => useLibrarianSearch({ ask: failing, words: async () => [] }));
    act(() => result.current.setText("quantum knitting"));
    act(() => result.current.submit());
    await settle();
    expect(result.current.phase).toBe("nothing");

    const { ask } = librarian([{ event: "done", data: { decision: "nothing" } }]);
    const second = renderHook(() => useLibrarianSearch({ ask, words: async () => [] }));
    act(() => second.result.current.setText("quantum knitting"));
    act(() => second.result.current.submit());
    await settle();
    expect(second.result.current.phase).toBe("nothing");
  });

  it("doesn't ask about a need shorter than three letters", async () => {
    const { ask } = librarian([]);
    const { result } = renderHook(() => useLibrarianSearch({ ask, words: async () => [] }));
    act(() => result.current.setText("ab"));
    await act(async () => {
      await vi.advanceTimersByTimeAsync(ASK_AFTER_MS * 2);
    });
    act(() => result.current.submit());
    expect(ask).not.toHaveBeenCalled();
  });
});
