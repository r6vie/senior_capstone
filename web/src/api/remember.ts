// What each tab last read, kept in memory only: coming back to it draws it at once and reads it again quietly, as the
// shelf does (Josef, 2026-12-08: going back home is instant). Anything this browser sends that changes data forgets
// all of it (client.ts, stream.ts), so a tab never shows what the member has just changed.

const kept = new Map<string, unknown>();
const reading = new Map<string, Promise<unknown>>();
let owner: string | null | undefined;
let version = 0;

/** The last read under `key`, or null. */
export function recall<T>(key: string): T | null {
  return (kept.get(key) as T | undefined) ?? null;
}

/** Runs `read`, sharing one already under way, and keeps what it gives unless something changed meanwhile. A read
 *  that gives null or fails keeps nothing. */
export function readAndRemember<T>(key: string, read: () => Promise<T>): Promise<T> {
  const waiting = reading.get(key);
  if (waiting) return waiting as Promise<T>;
  const asked = version;
  const request = read()
    .then((value) => {
      if (asked === version && value != null) kept.set(key, value);
      return value;
    })
    .finally(() => {
      if (reading.get(key) === request) reading.delete(key);
    });
  reading.set(key, request);
  return request;
}

/** Something changed: nothing remembered, or on its way, can be trusted. */
export function forgetPages(): void {
  version += 1;
  kept.clear();
  reading.clear();
}

/** Forgets everything when someone else signs in. */
export function rememberPagesFor(member: string | null): void {
  if (member === owner) return;
  owner = member;
  forgetPages();
}
