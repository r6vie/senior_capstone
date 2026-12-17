import { type FormEvent, type ReactNode, useId, useState } from "react";
import { Link } from "react-router-dom";
import { Button } from "../../ui/Button";
import { Spectacles } from "../../ui/Spectacles";
import { BookObject } from "../discovery/BookObject";
import { forgetJoin, NO_ANSWERS, type WhoDraft } from "./joinReturn";
import { ProgramField } from "./ProgramField";
import PROGRAMS from "./programs.json";
import type { RequestedBook } from "./RequestedBook";
import "./WhoCard.css";

// "Who are you?", asked before there's an account (software-factory issue 16, concept C, the library card). "No" is a
// soft block: nothing is sent or kept, and name, email and password are never shown.

const ROLES = [
  ["student", "A student"],
  ["professional", "A professional"],
] as const;
const STUDIED = [
  ["current_student", "I’m there now"],
  ["alumni", "I was there before"],
  ["not_cwru", "No"],
] as const;

/** There now: this year and the seven after. There before: this year back to 1940. */
function classYears(studied: WhoDraft["studied"]): string[] {
  const now = new Date().getFullYear();
  const length = studied === "current_student" ? 8 : now - 1939;
  return Array.from({ length }, (_, i) => String(studied === "current_student" ? now + i : now - i));
}

export function WhoCard({
  value,
  onChange,
  requested,
  children,
}: {
  value: WhoDraft;
  onChange: (next: WhoDraft) => void;
  /** The book a visitor asked to check out, so the reason they're here never leaves (Josef, 2026-12-06). */
  requested?: RequestedBook | null;
  /** The quiet link beside Continue. */
  children: ReactNode;
}) {
  const id = useId();
  const [tried, setTried] = useState(false);
  const { studied } = value;
  const blocked = studied === "not_cwru";
  const set = (change: Partial<WhoDraft>) => onChange({ ...value, ...change });

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (value.role && studied && !blocked) {
      const typed = value.program.trim().toLowerCase();
      const listed = PROGRAMS.find((program) => program.toLowerCase() === typed);
      // Words typed but not picked: show them as "Not listed", to be seen before they print on a book.
      if (typed && !listed && !value.notListed) {
        const card = event.currentTarget;
        requestAnimationFrame(() => card.querySelector<HTMLInputElement>(".who-other input")?.focus());
        return set({ notListed: true });
      }
      return set({ done: true, program: listed ?? value.program });
    }
    setTried(true);
    const missed = value.role ? "studied" : "role";
    event.currentTarget.querySelector<HTMLInputElement>(`input[name="${id}-${missed}"]`)?.focus();
  }

  function choices(
    name: "role" | "studied",
    question: string,
    options: typeof ROLES | typeof STUDIED,
    missed: string,
  ) {
    const error = tried && !value[name];
    return (
      <div className="who-row">
        <span className="who-q" id={`${id}-${name}-q`}>
          {question}
        </span>
        <div className="who-a">
          <div
            className="who-choices"
            role="radiogroup"
            aria-labelledby={`${id}-${name}-q`}
            aria-describedby={error ? `${id}-${name}-error` : undefined}
          >
            {options.map(([option, label]) => (
              <label className="choice who-choice" key={option}>
                <input
                  type="radio"
                  name={`${id}-${name}`}
                  checked={value[name] === option}
                  onChange={() => {
                    if (name === "role") return set({ role: option as WhoDraft["role"] });
                    const next = option as WhoDraft["studied"];
                    // "No" clears what's hidden; a change between the two keeps a year the new one can have.
                    if (next === "not_cwru") onChange({ ...NO_ANSWERS, role: value.role, studied: next });
                    else
                      set({
                        studied: next,
                        classYear: classYears(next).includes(value.classYear) ? value.classYear : "",
                      });
                  }}
                />
                <span>{label}</span>
              </label>
            ))}
          </div>
          {error && (
            <p className="who-missed" id={`${id}-${name}-error`} role="alert">
              {missed}
            </p>
          )}
        </div>
      </div>
    );
  }

  return (
    <form className="who-card" onSubmit={submit} noValidate>
      <div className="who-head" data-asked={requested ? true : undefined}>
        <h1 tabIndex={-1}>Who are you?</h1>
        <p>Trove is for Case Western Reserve students and alumni.</p>
        {requested ? (
          <div className="who-book" role="img" aria-label={`${requested.title}, by ${requested.author_name}`}>
            <BookObject
              id={requested.id}
              design={requested.design}
              book={{ title: requested.title, authorName: requested.author_name }}
            />
          </div>
        ) : (
          <Spectacles />
        )}
      </div>
      {choices("role", "Right now I’m", ROLES, "Choose student or professional.")}
      {choices(
        "studied",
        "Studied at Case Western Reserve?",
        STUDIED,
        "Tell us whether you’ve studied at Case Western.",
      )}
      {studied && !blocked && (
        <>
          <ProgramField value={value} onChange={set} />
          <div className="who-row">
            <div className="who-q">
              <label htmlFor={`${id}-year`}>Class year</label>
              <small id={`${id}-year-hint`}>Optional. Shown on your book.</small>
            </div>
            <div className="who-a field">
              <select
                id={`${id}-year`}
                className="who-year"
                aria-describedby={`${id}-year-hint`}
                value={value.classYear}
                onChange={(event) => set({ classYear: event.target.value })}
              >
                <option value="">Choose a year</option>
                {classYears(studied).map((year) => (
                  <option key={year}>{year}</option>
                ))}
              </select>
            </div>
          </div>
          <div className="who-row">
            <div className="who-q">
              <label htmlFor={`${id}-city`}>Where you live now</label>
              <small id={`${id}-city-hint`}>Optional. Helps people near you.</small>
            </div>
            <div className="who-a field">
              <input
                id={`${id}-city`}
                aria-describedby={`${id}-city-hint`}
                value={value.city}
                maxLength={120}
                autoComplete="address-level2"
                onChange={(event) => set({ city: event.target.value })}
              />
            </div>
          </div>
        </>
      )}
      {blocked ? (
        <div className="who-blocked" role="status" ref={(el) => el?.scrollIntoView?.({ block: "nearest" })}>
          <h2>Trove isn’t open to you yet.</h2>
          <p>
            Right now it’s only for Case Western Reserve students and alumni. We haven’t saved your answers.
          </p>
          <Link className="button button-secondary" to="/" onClick={forgetJoin}>
            Look around the shelf
          </Link>
          <b className="who-stamp" aria-hidden="true">
            Not open yet
          </b>
        </div>
      ) : (
        <div className="who-foot">
          <Button type="submit">Continue</Button>
          {children}
        </div>
      )}
    </form>
  );
}
