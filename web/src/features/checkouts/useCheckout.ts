import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../../api/client";
import type { components } from "../../api/schema";
import { parseApiDate } from "./time";

// One checkout, as its page needs it. There is no GET /checkouts/{id}: the page finds it in the member's own list
// (either side), or among their Past meets once it has left that list, and reads its conversation and meeting.

type Reading = components["schemas"]["ReadingCheckout"];
type Lending = components["schemas"]["LendingCheckout"];
type PastMeet = components["schemas"]["PastMeet"];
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
};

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
  };
}

export function fromLending(item: Lending): Checkout {
  return {
    id: item.id,
    role: "author",
    bookId: item.book_id,
    bookTitle: item.book_title,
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
  };
}

function fromPastMeet(item: PastMeet): Checkout {
  const reader = item.you_were === "reader";
  return {
    id: item.checkout_id,
    role: reader ? "reader" : "author",
    // A Past meet names the other person's book, which is the checked-out one only on the reader's side.
    bookId: reader ? (item.other_book?.id ?? null) : null,
    bookTitle: item.book_title,
    otherName: item.other_name,
    readerBook: reader ? null : (item.other_book ?? null),
    status: "returned",
    createdAt: parseApiDate(item.met_on),
    expiresAt: null,
    contact: item.contact ?? null,
    meetingStart: parseApiDate(item.met_on),
    canAnswer: item.did_you_meet.can_answer,
    myAnswer: item.did_you_meet.my_answer ?? null,
    turn: null,
    step: "past_meet",
    stepAt: null,
    cancelledBy: null,
    newMessages: false,
  };
}

export type CheckoutState =
  | { kind: "loading" }
  | { kind: "failed" }
  | { kind: "missing" }
  | { kind: "ready"; checkout: Checkout; thread: Thread | null; meeting: Meeting | null };

const POLL_MS = 20_000;

/** Loads the checkout, its conversation and its meeting, and keeps them fresh while the page is in view. */
export function useCheckout(id: string) {
  const [state, setState] = useState<CheckoutState>({ kind: "loading" });
  const generation = useRef(0);

  const load = useCallback(async () => {
    const mine = ++generation.current;
    try {
      const { data: lists } = await api.GET("/checkouts");
      if (!lists) {
        if (mine === generation.current) setState((was) => (was.kind === "ready" ? was : { kind: "failed" }));
        return;
      }
      const reading = lists.reading.find((item) => item.id === id);
      const lending = lists.lending.find((item) => item.id === id);
      let checkout = reading ? fromReading(reading) : lending ? fromLending(lending) : null;
      if (!checkout) {
        const { data: past } = await api.GET("/checkouts/past-meets");
        const found = past?.find((item) => item.checkout_id === id);
        if (found) checkout = fromPastMeet(found);
      }
      if (!checkout) {
        if (mine === generation.current) setState({ kind: "missing" });
        return;
      }
      const [thread, meeting] = await Promise.all([
        api
          .GET("/messages/{checkout_id}", { params: { path: { checkout_id: id } } })
          .then(({ data }) => data ?? null)
          .catch(() => null),
        checkout.status === "accepted"
          ? api
              .GET("/meetings/{checkout_id}", { params: { path: { checkout_id: id } } })
              .then(({ data }) => data ?? null)
              .catch(() => null)
          : Promise.resolve(null),
      ]);
      if (mine === generation.current) setState({ kind: "ready", checkout, thread, meeting });
    } catch {
      if (mine === generation.current) setState((was) => (was.kind === "ready" ? was : { kind: "failed" }));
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
