import { useId } from "react";

interface Props {
  label: string;
  value: string;
  onChange: (value: string) => void;
  type?: "text" | "email" | "password";
  hint?: string;
  autoComplete?: string;
  inputMode?: "numeric";
  /** Off for names: a phone otherwise "corrects" one it doesn't know into a word. */
  autoCorrect?: "off";
  spellCheck?: boolean;
}

export function TextField({
  label,
  value,
  onChange,
  type = "text",
  hint,
  autoComplete,
  inputMode,
  autoCorrect,
  spellCheck,
}: Props) {
  const id = useId();
  return (
    <label htmlFor={id} className="field">
      <span>{label}</span>
      <input
        id={id}
        type={type}
        value={value}
        autoComplete={autoComplete}
        inputMode={inputMode}
        autoCorrect={autoCorrect}
        spellCheck={spellCheck}
        onChange={(event) => onChange(event.target.value)}
      />
      {hint && <small className="muted">{hint}</small>}
    </label>
  );
}
