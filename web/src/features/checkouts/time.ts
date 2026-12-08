// Times on the checkout screens, always in the browser's own zone. The API sends some times without a zone: they
// are all UTC.

export const HALF_HOUR = 30 * 60 * 1000;
const DAY = 24 * 60 * 60 * 1000;

export function parseApiDate(value: string): Date {
  return new Date(/(Z|[+-]\d\d:\d\d)$/i.test(value) ? value : `${value}Z`);
}

/** The browser's zone as an IANA name ("America/New_York"), sent to the API so emails use it. */
export function browserZone(): string | null {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || null;
  } catch {
    return null;
  }
}

/** The zone as words for the week's header: "Eastern Time" (plain text, not a setting; 12-07). */
export function zoneName(date = new Date()): string {
  try {
    const part = new Intl.DateTimeFormat("en-US", { timeZoneName: "longGeneric" })
      .formatToParts(date)
      .find((piece) => piece.type === "timeZoneName");
    if (part?.value) return part.value;
  } catch {
    // An older browser without longGeneric: the zone's own name will do.
  }
  return browserZone() ?? "";
}

/** "4:00 PM" */
export function clock(date: Date): string {
  return date.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" });
}

/** "4:00", "10:30": a half-hour without its AM or PM, as a button or a pick says it. */
export function shortClock(date: Date): string {
  return clock(date).replace(/\s?[AP]M$/i, "");
}

/** "10", "3:30": a stretch's ends, as its label says them ("10–12"). */
function bareHour(date: Date): string {
  const hours = date.getHours() % 12 || 12;
  return date.getMinutes() ? `${hours}:${String(date.getMinutes()).padStart(2, "0")}` : String(hours);
}

export function stretchLabel(start: Date, end: Date): string {
  return `${bareHour(start)}–${bareHour(end)}`;
}

/** "Thursday, December 10" */
export function longDay(date: Date): string {
  return date.toLocaleDateString("en-US", { weekday: "long", month: "long", day: "numeric" });
}

/** "December 5" */
export function monthDay(date: Date): string {
  return date.toLocaleDateString("en-US", { month: "long", day: "numeric" });
}

/** "Dec 5", beside a message or a line. */
export function shortDay(date: Date): string {
  return date.toLocaleDateString("en-US", { month: "short", day: "numeric" });
}

/** "Thursday" within a week either way; "December 17" further off. */
export function dayWord(date: Date, now = new Date()): string {
  const days = Math.round((startOfDay(date).getTime() - startOfDay(now).getTime()) / DAY);
  if (days >= -6 && days <= 6) return date.toLocaleDateString("en-US", { weekday: "long" });
  return monthDay(date);
}

/** "Thursday at 4:00 PM" */
export function dayAt(date: Date, now = new Date()): string {
  return `${dayWord(date, now)} at ${clock(date)}`;
}

/** "Thursday at 4:00", as a button says it. */
export function dayAtShort(date: Date, now = new Date()): string {
  return `${dayWord(date, now)} at ${shortClock(date)}`;
}

/** "4:00 to 4:30 PM", the AM or PM said once when both ends share it. */
export function span(start: Date, minutes: number): string {
  const end = new Date(start.getTime() + minutes * 60 * 1000);
  const a = clock(start);
  const b = clock(end);
  return a.slice(-2) === b.slice(-2) ? `${shortClock(start)} to ${b}` : `${a} to ${b}`;
}

export function startOfDay(date: Date): Date {
  const day = new Date(date);
  day.setHours(0, 0, 0, 0);
  return day;
}

/** Monday 00:00 of the week holding `date`. */
export function weekStart(date: Date): Date {
  const day = startOfDay(date);
  day.setDate(day.getDate() - ((day.getDay() + 6) % 7));
  return day;
}

export function addDays(date: Date, days: number): Date {
  const next = new Date(date);
  next.setDate(next.getDate() + days);
  return next;
}

export function sameDay(a: Date, b: Date): boolean {
  return startOfDay(a).getTime() === startOfDay(b).getTime();
}

/** "December 7 to 13", or "November 30 to December 6". */
export function weekLabel(monday: Date): string {
  const sunday = addDays(monday, 6);
  return monday.getMonth() === sunday.getMonth()
    ? `${monthDay(monday)} to ${sunday.getDate()}`
    : `${monthDay(monday)} to ${monthDay(sunday)}`;
}

export type Stretch = { start: string; end: string };

/** Every half-hour inside the stretches, as its start in ms. */
export function halfHoursOf(stretches: Stretch[]): Set<number> {
  const slots = new Set<number>();
  for (const stretch of stretches) {
    const end = parseApiDate(stretch.end).getTime();
    for (let at = parseApiDate(stretch.start).getTime(); at < end; at += HALF_HOUR) slots.add(at);
  }
  return slots;
}

/** Back to stretches: runs of touching half-hours, joined. */
export function stretchesOf(slots: Iterable<number>): Stretch[] {
  const sorted = [...slots].sort((a, b) => a - b);
  const stretches: Stretch[] = [];
  let first: number | null = null;
  let last = 0;
  for (const at of sorted) {
    if (first !== null && at === last + HALF_HOUR) {
      last = at;
      continue;
    }
    if (first !== null) stretches.push(stretchFrom(first, last));
    first = at;
    last = at;
  }
  if (first !== null) stretches.push(stretchFrom(first, last));
  return stretches;
}

function stretchFrom(first: number, last: number): Stretch {
  return { start: new Date(first).toISOString(), end: new Date(last + HALF_HOUR).toISOString() };
}
