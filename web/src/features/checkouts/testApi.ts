import { vi } from "vitest";

// A fake of the typed client for these pages: each path answers from a table, so a test sets only what it needs.
type Answer = { data?: unknown; error?: unknown; status?: number };
export type Routes = Record<string, Answer | ((options: unknown) => Answer)>;

export function fakeApi() {
  const routes: { GET: Routes; POST: Routes; PUT: Routes } = { GET: {}, POST: {}, PUT: {} };
  const answer = (method: "GET" | "POST" | "PUT") =>
    vi.fn(async (path: string, options?: unknown) => {
      const found = routes[method][path];
      const result = typeof found === "function" ? found(options) : found;
      const status = result?.status ?? (result?.error ? 400 : 200);
      return {
        data: result?.data,
        error: result?.error,
        response: { ok: status < 300, status, headers: new Headers() },
      };
    });
  return { routes, GET: answer("GET"), POST: answer("POST"), PUT: answer("PUT") };
}
