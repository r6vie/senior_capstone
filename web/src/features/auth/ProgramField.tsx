import { useId, useState } from "react";
import type { WhoDraft } from "./joinReturn";
// CWRU's degree programs, without minors and certificates, from bulletin.case.edu/academic-programs (2026-12-16).
import PROGRAMS from "./programs.json";

const NOT_LISTED = "Not listed";

/** A drop-down you can type in. Its own list, not a <datalist>, so it looks like Trove and can offer "Not listed",
 *  which opens a plain box. Words typed but not picked become "Not listed" at Continue (WhoCard). */
export function ProgramField({
  value,
  onChange,
}: {
  value: WhoDraft;
  onChange: (change: Partial<WhoDraft>) => void;
}) {
  const id = useId();
  const [open, setOpen] = useState(false);
  // What's been typed since the list opened; until then the whole list shows.
  const [typed, setTyped] = useState("");
  const [at, setAt] = useState(-1);
  const words = typed.toLowerCase().split(/\s+/).filter(Boolean);
  const found = PROGRAMS.filter((program) => words.every((word) => program.toLowerCase().includes(word)));
  const options = [...found, NOT_LISTED];

  function show(next: boolean) {
    setOpen(next);
    setTyped("");
    setAt(-1);
  }

  function pick(option: string) {
    onChange(
      option === NOT_LISTED ? { program: "", notListed: true } : { program: option, notListed: false },
    );
    show(false);
  }

  function move(to: number) {
    setAt(to);
    document.getElementById(`${id}-${to}`)?.scrollIntoView?.({ block: "nearest" });
  }

  return (
    <div className="who-row">
      <div className="who-q">
        <label htmlFor={id}>Program</label>
        <small id={`${id}-hint`}>Optional. Shown on your book.</small>
      </div>
      <div className="who-a field">
        <div className="who-combo">
          <input
            id={id}
            role="combobox"
            aria-expanded={open}
            aria-controls={`${id}-list`}
            aria-autocomplete="list"
            aria-activedescendant={open && at >= 0 ? `${id}-${at}` : undefined}
            aria-describedby={`${id}-hint`}
            autoComplete="off"
            maxLength={120}
            placeholder="Type to search"
            value={value.notListed ? NOT_LISTED : value.program}
            // What's there is selected, so typing replaces a picked program instead of adding to it.
            onFocus={(event) => {
              event.target.select();
              show(true);
            }}
            onMouseUp={(event) => event.preventDefault()}
            onClick={() => setOpen(true)}
            onBlur={() => show(false)}
            onChange={(event) => {
              onChange({ program: event.target.value, notListed: false });
              setOpen(true);
              setTyped(event.target.value);
              setAt(-1);
            }}
            onKeyDown={(event) => {
              if (event.key === "ArrowDown" || event.key === "ArrowUp") {
                event.preventDefault();
                if (!open) return show(true);
                const step = event.key === "ArrowDown" ? 1 : -1;
                move(at < 0 && step < 0 ? options.length - 1 : (at + step + options.length) % options.length);
              } else if (event.key === "Enter" && open) {
                event.preventDefault();
                if (at >= 0) pick(options[at] as string);
                else show(false);
              } else if (event.key === "Escape" && open) {
                event.preventDefault();
                event.stopPropagation();
                show(false);
              }
            }}
          />
          {open && (
            <div
              className="who-list"
              id={`${id}-list`}
              role="listbox"
              aria-label="Programs"
              // Out of the Tab order (a scrolling box would be in it), and pressing it keeps focus in the box above,
              // so the list doesn't close before a click lands.
              tabIndex={-1}
              onMouseDown={(event) => event.preventDefault()}
            >
              {options.map((option, i) => (
                // biome-ignore lint/a11y/useKeyWithClickEvents: the keyboard stays in the combobox above
                <div
                  key={option}
                  id={`${id}-${i}`}
                  role="option"
                  tabIndex={-1}
                  aria-selected={i === at}
                  onClick={() => pick(option)}
                >
                  {option}
                </div>
              ))}
            </div>
          )}
        </div>
        {value.notListed && (
          <label className="who-other">
            Your program
            <input
              value={value.program}
              maxLength={120}
              onChange={(event) => onChange({ program: event.target.value })}
            />
          </label>
        )}
      </div>
    </div>
  );
}
