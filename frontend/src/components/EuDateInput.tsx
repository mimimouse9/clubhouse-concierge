import { useEffect, useRef, useState } from "react";
import { Calendar } from "lucide-react";
import { formatEuDate, parseEuDateToIso } from "../utils/formatDate";

interface EuDateInputProps {
  id: string;
  /** Canonical ISO YYYY-MM-DD value. */
  value: string;
  onChange: (isoValue: string) => void;
  required?: boolean;
}

/**
 * Always displays and accepts European DD.MM.YYYY dates regardless of browser
 * locale, while offering a native calendar picker via the inline icon.
 */
export function EuDateInput({ id, value, onChange, required }: EuDateInputProps) {
  const [text, setText] = useState(() => formatEuDate(value));
  const nativeRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    setText(formatEuDate(value));
  }, [value]);

  const handleTextChange = (raw: string) => {
    setText(raw);
    const parsed = parseEuDateToIso(raw);
    if (parsed) onChange(parsed);
  };

  const handleBlur = () => {
    const parsed = parseEuDateToIso(text);
    if (parsed) {
      setText(formatEuDate(parsed));
    } else {
      setText(formatEuDate(value));
    }
  };

  const openPicker = () => {
    const el = nativeRef.current;
    if (!el) return;
    if (typeof el.showPicker === "function") {
      el.showPicker();
    } else {
      el.focus();
      el.click();
    }
  };

  return (
    <div className="date-input-wrap">
      <input
        id={id}
        type="text"
        inputMode="numeric"
        placeholder="DD.MM.YYYY"
        value={text}
        onChange={(e) => handleTextChange(e.target.value)}
        onBlur={handleBlur}
        required={required}
        className="mono"
        aria-label="Date in DD.MM.YYYY format"
      />
      <button
        type="button"
        className="date-picker-btn"
        onClick={openPicker}
        aria-label="Open calendar picker"
        tabIndex={-1}
      >
        <Calendar size={14} />
      </button>
      <input
        ref={nativeRef}
        type="date"
        value={value}
        onChange={(e) => {
          if (e.target.value) onChange(e.target.value);
        }}
        className="date-native-hidden"
        tabIndex={-1}
        aria-hidden="true"
      />
    </div>
  );
}
