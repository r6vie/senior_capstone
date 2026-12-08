// Checkouts as the API sends them, for the page tests.

export const NOW = new Date();

export function inDays(days: number, hour = 16, minute = 0): string {
  const at = new Date(NOW);
  at.setDate(at.getDate() + days);
  at.setHours(hour, minute, 0, 0);
  return at.toISOString();
}

export const reading = (extra: Record<string, unknown> = {}) => ({
  id: "c1",
  book_id: "book-ingrid",
  book_title: "Check the slats first",
  author_name: "Ingrid Solberg",
  card: "Could you walk me through the table?",
  status: "waiting",
  created_at: "2026-12-05T15:00:00Z",
  expires_at: "2026-12-12T15:00:00Z",
  author_contact: null,
  new_messages: false,
  meeting_start: null,
  did_you_meet: null,
  turn: "theirs",
  step: "asked",
  step_at: "2026-12-05T15:00:00Z",
  cancelled_by: null,
  ended: null,
  ended_at: null,
  you_reported: false,
  meeting_link: null,
  meeting_place: null,
  calendar_stale: false,
  meeting_was: null,
  can_check_out_again: false,
  ...extra,
});

export const lending = (extra: Record<string, unknown> = {}) => ({
  id: "c2",
  book_id: "book-bea",
  book_title: "Twelve minutes to the bell",
  reader_name: "Theo Lindqvist",
  reader_book: { id: "book-theo", title: "The quiet half of the orchestra", design: null },
  card: "How do you plan twelve minutes?",
  status: "waiting",
  created_at: "2026-12-05T15:00:00Z",
  expires_at: "2026-12-12T15:00:00Z",
  reader_contact: null,
  new_messages: false,
  meeting_start: null,
  did_you_meet: null,
  turn: "yours",
  step: "answer",
  step_at: "2026-12-12T15:00:00Z",
  cancelled_by: null,
  ended: null,
  ended_at: null,
  you_reported: false,
  meeting_link: null,
  meeting_place: null,
  calendar_stale: false,
  meeting_was: null,
  can_unblock: false,
  ...extra,
});

export const thread = (messages: unknown[] = [], extra: Record<string, unknown> = {}) => ({
  checkout_id: "c1",
  book_title: "Check the slats first",
  other_name: "Ingrid Solberg",
  can_write: true,
  open_until: null,
  messages,
  ...extra,
});

export const message = (extra: Record<string, unknown> = {}) => ({
  id: "m1",
  kind: "checkout_note",
  from_me: true,
  sender_name: "Bea Okonkwo",
  text: "Could you walk me through the table?",
  sent_at: "2026-12-05T15:00:00Z",
  event: null,
  ...extra,
});

export const meeting = (extra: Record<string, unknown> = {}) => ({
  checkout_id: "c1",
  book_title: "Check the slats first",
  other_name: "Ingrid Solberg",
  minutes: 30,
  my_times: [],
  their_times: [],
  shared_times: [],
  start: null,
  video_link: null,
  place_note: null,
  my_free_time: [],
  their_free_time: [],
  their_free_time_passed: false,
  picks_from: inDays(0, 0),
  picks_until: inDays(21, 23),
  picked_by: null,
  calendar_stale: false,
  ...extra,
});
