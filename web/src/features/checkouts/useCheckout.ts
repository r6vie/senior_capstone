import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../../api/client";
import { type PageErrorKind, pageErrorKind, requestRef } from "../../api/errors";
import type { components } from "../../api/schema";
import { parseApiDate } from "./time";

// One checkout, as its page needs it: GET /checkouts/{id} (either side, any id of the conversation gives its newest
// checkout), its conversation and, after the yes, its meeting.

type Reading = components["schemas"]["ReadingCheckout"];
type Lending = components["schemas"]["LendingCheckout"];
export type Contact = components["schemas"]["Contact"];
export type Meeting = components["schemas"]["MeetingView"];
export type Thread = components["schemas"]["Thread"];
export type ThreadMessage = components["schemas"]["Message"];
export type Step = Reading["step"];
type ReaderBook = components["schemas"]["ReaderBook"];

export type Checkout = {
  id: string;
  role: "reader" | "author";
  /** The book that was checked out: the author's. */
  bookId: string | null;
  bookTitle: string;
  /** Its cover design (null: the art from its id); left out, the screen looks the book up (bookDesigns.ts). */
  bookDesign?: string | null;
  otherName: string;
  /** The reader's own book, on the author's side, if it's on the shelf. */
  readerBook: ReaderBook | null;
  /** Reader: waiting, accepted, cancelled, unavailable, returned. Author: waiting, accepted, closed. A Past meet
   *  found only among Past meets: returned. */
  status: string;
  createdAt: Date;
  expiresAt: Date | null;
  contact: Contact | null;
  meetingStart: Date | null;
  canAnswer: boolean;
  myAnswer: "met" | "not_yet" | "no" | null;
  turn: "yours" | "theirs" | null;
  step: Step;
  stepAt: Date | null;
  cancelledBy: "you" | "them" | null;
  newMessages: boolean;
  /** How it ended, for this viewer (the ends table); null while it's open. */
  ended: Ended | null;
  endedAt: Date | null;
  /** Once it ended, the time that had been confirmed. */
  meetingWas: Date | null;
  youReported: boolean;
  meetingLink: string | null;
  meetingPlace: string | null;
  /** The time changed since the invite was downloaded: Update my calendar. */
  calendarStale: boolean;
  /** Reader: Check out again is allowed now. */
  canAgain: boolean;
  /** Author: this reader was blocked here, and can be unblocked. */
  canUnblock: boolean;
  /** Author, once it ended unavailable: she declined, or it lapsed with no answer. The reader never gets it. */
  unavailableBecause: "declined" | "expired" | null;
};

export type Ended = NonNullable<Reading["ended"]>;

export function firstName(name: string): string {
  return name.trim().split(/\s+/)[0] ?? name;
}

function date(value: string | null | undefined): Date | null {
  return value ? parseApiDate(value) : null;
}

export function fromReading(item: Reading): Checkout {
  return {
    id: item.id,
    role: "reader",
    bookId: item.book_id,
    bookTitle: item.book_title,
    bookDesign: item.book_design,
    otherName: item.author_name,
    readerBook: null,
    status: item.status,
    createdAt: parseApiDate(item.created_at),
    expiresAt: date(item.expires_at),
    contact: item.author_contact ?? null,
    meetingStart: date(item.meeting_start),
    canAnswer: Boolean(item.did_you_meet?.can_answer),
    myAnswer: item.did_you_meet?.my_answer ?? null,
    turn: item.turn ?? null,
    step: item.step ?? "closed",
    stepAt: date(item.step_at),
    cancelledBy: item.cancelled_by ?? null,
    newMessages: Boolean(item.new_messages),
    ended: item.ended ?? null,
    endedAt: date(item.ended_at),
    meetingWas: date(item.meeting_was),
    youReported: Boolean(item.you_reported),
    meetingLink: item.meeting_link ?? null,
    meetingPlace: item.meeting_place ?? null,
    calendarStale: Boolean(item.calendar_stale),
    canAgain: Boolean(item.can_check_out_again),
    canUnblock: false,
    unavailableBecause: null,
  };
}

export function fromLending(item: Lending): Checkout {
  return {
    id: item.id,
    role: "author",
    bookId: item.book_id,
    bookTitle: item.book_title,
    bookDesign: item.book_design,
    otherName: item.reader_name,
    readerBook: item.reader_book ?? null,
    status: item.status,
    createdAt: parseApiDate(item.created_at),
    expiresAt: date(item.expires_at),
    contact: item.reader_contact ?? null,
    meetingStart: date(item.meeting_start),
    canAnswer: Boolean(item.did_you_meet?.can_answer),
    myAnswer: item.did_you_meet?.my_answer ?? null,
    turn: item.turn ?? null,
    step: item.step ?? "closed",
    stepAt: date(item.step_at),
    cancelledBy: item.cancelled_by ?? null,
    newMessages: Boolean(item.new_messages),
    ended: item.ended ?? null,
    endedAt: date(item.ended_at),
    meetingWas: date(item.meeting_was),
    youReported: Boolean(item.you_reported),
    meetingLink: item.meeting_link ?? null,
    meetingPlace: item.meeting_place ?? null,
    calendarStale: Boolean(item.calendar_stale),
    canAgain: false,
    canUnblock: Boolean(item.can_unblock),
    unavailableBecause: item.unavailable_because ?? null,
  };
}

export type CheckoutState =
  | { kind: "loading" }
  /** The error page: lost (404/403), broke, offline or the Librarian away, and the request's reference. */
  | { kind: "error"; page: PageErrorKind; ref: string | null }
  | { kind: "ready"; checkout: Checkout; thread: Thread | null; meeting: Meeting | null };

const POLL_MS = 20_000;

/** Loads the checkout, its conversation and its meeting, and keeps them fresh while the page is in view. */
export function useCheckout(id: string) {
  const [state, setState] = useState<CheckoutState>({ kind: "loading" });
  const generation = useRef(0);

  const load = useCallback(async () => {
    const mine = ++generation.current;
    try {
      const {
        data: page,
        error,
        response,
      } = await api.GET("/checkouts/{checkout_id}", {
        params: { path: { checkout_id: id } },
      });
      const checkout = page?.reading
        ? fromReading(page.reading)
        : page?.lending
          ? fromLending(page.lending)
          : null;
      if (!checkout) {
        if (mine !== generation.current) return;
        const failed: CheckoutState = {
          kind: "error",
          page: pageErrorKind(error, response),
          ref: requestRef(response),
        };
        // A checkout that has gone shows as gone; a passing failure keeps what's already on screen.
        setState((was) => (was.kind === "ready" && failed.page !== "lost" ? was : failed));
        return;
      }
      const [thread, meeting] = await Promise.all([
        api
          .GET("/messages/{checkout_id}", { params: { path: { checkout_id: checkout.id } } })
          .then(({ data }) => data ?? null)
          .catch(() => null),
        checkout.status === "accepted"
          ? api
              .GET("/meetings/{checkout_id}", { params: { path: { checkout_id: checkout.id } } })
              .then(({ data }) => data ?? null)
              .catch(() => null)
          : Promise.resolve(null),
      ]);
      if (mine === generation.current) setState({ kind: "ready", checkout, thread, meeting });
    } catch {
      if (mine === generation.current)
        setState((was) => (was.kind === "ready" ? was : { kind: "error", page: "offline", ref: null }));
    }
  }, [id]);

  useEffect(() => {
    setState({ kind: "loading" });
    void load();
  }, [load]);

  useEffect(() => {
    const timer = window.setInterval(() => {
      if (document.visibilityState === "visible") void load();
    }, POLL_MS);
    const onVisible = () => {
      if (document.visibilityState === "visible") void load();
    };
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [load]);

  /** Put a fresh meeting in place (the API answers a change with it) without waiting for the next load. */
  const setMeeting = useCallback((meeting: Meeting) => {
    setState((was) => (was.kind === "ready" ? { ...was, meeting } : was));
  }, []);

  const setThread = useCallback((update: (thread: Thread) => Thread) => {
    setState((was) => (was.kind === "ready" && was.thread ? { ...was, thread: update(was.thread) } : was));
  }, []);

  return { state, reload: load, setMeeting, setThread };
}
