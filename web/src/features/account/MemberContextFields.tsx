import { useId } from "react";
import type { components } from "../../api/schema";
import "./MemberContextFields.css";

export type MemberContext = components["schemas"]["MemberContextUpdate"];
export type Affiliation = MemberContext["affiliations"][number];

const AFFILIATIONS: { value: Affiliation; label: string }[] = [
  { value: "current_student", label: "Current student" },
  { value: "alumni", label: "Alumni" },
  { value: "not_cwru", label: "Not part of CWRU" },
];
// Someone with no CWRU tie can't also be a student or alum, so choosing either side clears the other.
const NOT_CWRU: Affiliation = "not_cwru";

export function MemberContextFields({
  affiliations,
  founder,
  onAffiliationsChange,
  onFounderChange,
  founderNeedsPlace = false,
}: {
  affiliations: Affiliation[];
  founder: boolean;
  onAffiliationsChange: (affiliations: Affiliation[]) => void;
  onFounderChange: (founder: boolean) => void;
  /** Settings saves founder with a place, so with none ticked it rests, dimmed (UI Design, 2026-12-07). */
  founderNeedsPlace?: boolean;
}) {
  const founderOff = founderNeedsPlace && affiliations.length === 0;
  const whyOff = useId();
  function change(value: Affiliation, checked: boolean) {
    onAffiliationsChange(
      AFFILIATIONS.map((option) => option.value).filter((option) => {
        if (option === value) return checked;
        if (checked && (option === NOT_CWRU || value === NOT_CWRU)) return false;
        return affiliations.includes(option);
      }),
    );
  }

  return (
    <fieldset className="member-context">
      <legend>Your place in the CWRU community</legend>
      <div className="member-context-choices">
        {AFFILIATIONS.map(({ value, label }) => (
          <label className="choice" key={value}>
            <input
              type="checkbox"
              checked={affiliations.includes(value)}
              onChange={(event) => change(value, event.target.checked)}
            />
            <span>{label}</span>
          </label>
        ))}
        {/* Resting stays focusable, so a screen reader can hear why; only the words it reads are added. */}
        <label className="choice" data-off={founderOff || undefined}>
          <input
            type="checkbox"
            checked={founder}
            aria-disabled={founderOff || undefined}
            aria-describedby={founderOff ? whyOff : undefined}
            // Controlled: ignoring the change while resting is enough to keep the box as it was.
            onChange={(event) => {
              if (!founderOff) onFounderChange(event.target.checked);
            }}
          />
          <span>I am a founder</span>
        </label>
        {founderOff && (
          <span id={whyOff} className="visually-hidden">
            Choose your place at CWRU first
          </span>
        )}
      </div>
    </fieldset>
  );
}
