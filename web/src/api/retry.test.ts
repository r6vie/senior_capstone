import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { withQuietRetries } from "./retry";

const ok = () => new Response(JSON.stringify({ id: "b1" }), { status: 200 });
const down = (headers?: Record<string, string>) =>
  new Response(JSON.stringify({ detail: "The database is temporarily unavailable." }), {
    status: 503,
    headers,
  });

beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());

/** Runs the wrapped fetch to the end, letting its waits pass; returns the result and when it came. */
async function run(fetcher: (request: Request) => Promise<Response>, request: Request) {
  const started = Date.now();
  const settled = withQuietRetries(fetcher)(request).then(
    (response) => ({ response, error: null as unknown }),
    (error: unknown) => ({ response: null, error }),
  );
  await vi.runAllTimersAsync();
  return { ...(await settled), ms: Date.now() - started };
}

describe("a read during a brief API restart (Josef 2026-12-08)", () => {
  it("retries a 503 quietly, honouring Retry-After, and returns the answer once the API is back", async () => {
    const fetcher = vi.fn<(request: Request) => Promise<Response>>();
    fetcher.mockResolvedValueOnce(down({ "Retry-After": "2" })).mockResolvedValueOnce(ok());
    const { response, ms } = await run(fetcher, new Request("http://test/api/books/b1"));
    expect(response?.status).toBe(200);
    expect(fetcher).toHaveBeenCalledTimes(2);
    expect(ms).toBe(2000);
  });

  it("retries a network failure, then succeeds", async () => {
    const fetcher = vi.fn<(request: Request) => Promise<Response>>();
    fetcher.mockRejectedValueOnce(new TypeError("Failed to fetch")).mockResolvedValueOnce(ok());
    const { response } = await run(fetcher, new Request("http://test/api/books/b1"));
    expect(response?.status).toBe(200);
  });

  it("gives up after three retries over about three seconds, and the error shows then", async () => {
    const fetcher = vi.fn(async () => down());
    const { response, ms } = await run(fetcher, new Request("http://test/api/books/b1"));
    expect(response?.status).toBe(503);
    expect(fetcher).toHaveBeenCalledTimes(4);
    expect(ms).toBe(3000);

    const offline = vi.fn(async () => {
      throw new TypeError("Failed to fetch");
    });
    const failed = await run(offline, new Request("http://test/api/books/b1"));
    expect(failed.error).toBeInstanceOf(TypeError);
    expect(offline).toHaveBeenCalledTimes(4);
  });

  it("doesn't wait out a long Retry-After: that is no blip", async () => {
    const fetcher = vi.fn(async () => down({ "Retry-After": "60" }));
    const { response } = await run(fetcher, new Request("http://test/api/books/b1"));
    expect(response?.status).toBe(503);
    expect(fetcher).toHaveBeenCalledTimes(1);
  });

  it("never retries a write", async () => {
    const fetcher = vi.fn(async () => down());
    for (const method of ["POST", "PUT", "PATCH", "DELETE"]) {
      fetcher.mockClear();
      const { response } = await run(
        fetcher,
        new Request("http://test/api/checkouts", { method, body: "{}" }),
      );
      expect(response?.status).toBe(503);
      expect(fetcher).toHaveBeenCalledTimes(1);
    }
    const offline = vi.fn(async () => {
      throw new TypeError("Failed to fetch");
    });
    const failed = await run(
      offline,
      new Request("http://test/api/checkouts", { method: "POST", body: "{}" }),
    );
    expect(failed.error).toBeInstanceOf(TypeError);
    expect(offline).toHaveBeenCalledTimes(1);
  });

  it("shows the Librarian away at once rather than retrying it", async () => {
    const fetcher = vi.fn(
      async () => new Response(JSON.stringify({ detail: "away", code: "ai_unavailable" }), { status: 503 }),
    );
    const { response } = await run(fetcher, new Request("http://test/api/interview"));
    expect(response?.status).toBe(503);
    expect(fetcher).toHaveBeenCalledTimes(1);
  });

  it("passes other errors straight through, and stops when the read is aborted", async () => {
    const lost = vi.fn(async () => new Response("{}", { status: 404 }));
    expect((await run(lost, new Request("http://test/api/books/x"))).response?.status).toBe(404);
    expect(lost).toHaveBeenCalledTimes(1);

    const controller = new AbortController();
    const fetcher = vi.fn(async () => down());
    const pending = withQuietRetries(fetcher)(
      new Request("http://test/api/books/b1", { signal: controller.signal }),
    );
    const outcome = pending.catch((error: unknown) => error);
    await vi.advanceTimersByTimeAsync(10);
    controller.abort();
    await vi.runAllTimersAsync();
    expect(await outcome).toBeDefined();
    expect(fetcher).toHaveBeenCalledTimes(1);
  });
});
