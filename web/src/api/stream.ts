import { SESSION_ENDED, session } from "./client";
import { forgetPages } from "./remember";

// Server-sent events from a POST. EventSource can only GET, so this reads the response body as it streams and
// hands over each event as it completes. The same CSRF header and cookie as every other call (client.ts).

export type StreamEvent = { event: string; data: unknown };

/** Parses complete events out of `buffer`; returns them and what is left over for the next chunk. */
export function parseEvents(buffer: string): { events: StreamEvent[]; rest: string } {
  const events: StreamEvent[] = [];
  const blocks = buffer.replace(/\r\n/g, "\n").split("\n\n");
  const rest = blocks.pop() ?? "";
  for (const block of blocks) {
    let event = "message";
    const data: string[] = [];
    for (const line of block.split("\n")) {
      if (line.startsWith("event:")) event = line.slice(6).trim();
      else if (line.startsWith("data:")) data.push(line.slice(5).replace(/^ /, ""));
    }
    if (!data.length) continue;
    try {
      events.push({ event, data: JSON.parse(data.join("\n")) });
    } catch {
      // A line that isn't JSON isn't one of ours; skip it rather than end the stream.
    }
  }
  return { events, rest };
}

/** The stream couldn't start: `status` is the response's (429 when the member is past the hour's limit, with
 *  `retryAfter` the seconds until it clears, when the server says). */
export class StreamError extends Error {
  readonly status: number;
  readonly retryAfter: number | null;
  constructor(status: number, retryAfter: number | null = null) {
    super(`The stream couldn’t start (${status}).`);
    this.status = status;
    this.retryAfter = retryAfter;
  }
}

/** POSTs `body` and calls `onEvent` for each event as it arrives. Resolves when the stream ends; rejects if it
 *  can't start, or is aborted through `signal`. */
export async function postEvents(
  path: string,
  body: unknown,
  onEvent: (event: StreamEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  forgetPages();
  const response = await fetch(`/api${path}`, {
    method: "POST",
    credentials: "same-origin",
    headers: { "Content-Type": "application/json", Accept: "text/event-stream", "X-Trove-CSRF": "1" },
    body: JSON.stringify(body),
    signal,
  });
  if (response.status === 401 && session.get()) {
    session.clear();
    window.dispatchEvent(new Event(SESSION_ENDED));
  }
  if (!response.ok || !response.body) {
    const wait = Number(response.headers.get("Retry-After"));
    throw new StreamError(response.status, Number.isFinite(wait) && wait > 0 ? wait : null);
  }
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    const { events, rest } = parseEvents(buffer + value);
    buffer = rest;
    for (const event of events) onEvent(event);
  }
  const { events } = parseEvents(`${buffer}\n\n`);
  for (const event of events) onEvent(event);
}
