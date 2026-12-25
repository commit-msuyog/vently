import { useState, type KeyboardEvent } from "react";

import { cleanList } from "../lib/lists";

type Props = {
  label: string;
  values: string[];
  onChange: (values: string[]) => void;
  placeholder?: string;
};

/** Type a value and press Enter or comma to add it. */
export default function TagInput({ label, values, onChange, placeholder }: Props) {
  const [text, setText] = useState("");

  function add() {
    if (text.trim()) {
      onChange(cleanList([...values, text]));
    }

    setText("");
  }

  function onKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === "Enter" || event.key === ",") {
      event.preventDefault();
      add();
    } else if (event.key === "Backspace" && !text && values.length) {
      onChange(values.slice(0, -1));
    }
  }

  return (
    <div className="field">
      <label>
        {label}
        <input
          value={text}
          placeholder={placeholder ?? "Type and press Enter"}
          onChange={(event) => setText(event.target.value)}
          onKeyDown={onKeyDown}
          onBlur={add}
        />
      </label>
      {values.length > 0 && (
        <ul className="chips">
          {values.map((value) => (
            <li key={value} className="chip">
              {value}
              <button
                type="button"
                aria-label={`Remove ${value}`}
                onClick={() => onChange(values.filter((item) => item !== value))}
              >
                ×
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
