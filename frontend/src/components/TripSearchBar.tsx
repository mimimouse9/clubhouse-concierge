import { useState } from "react";
import { Loader2, Plus, Search, X } from "lucide-react";
import { formatEuDate } from "../utils/formatDate";
import { EuDateInput } from "./EuDateInput";

interface TripSearchBarProps {
  courseName: string;
  playDate: string;
  playDates: string[];
  hotelLocation: string;
  preferredTeeTime: string;
  warmupMinutes: number;
  loading: boolean;
  onChange: (field: string, value: string | number) => void;
  onAddDate: (isoDate: string) => void;
  onRemoveDate: (isoDate: string) => void;
  onSubmit: () => void;
}

export function TripSearchBar({
  courseName,
  playDate,
  playDates,
  hotelLocation,
  preferredTeeTime,
  warmupMinutes,
  loading,
  onChange,
  onAddDate,
  onRemoveDate,
  onSubmit,
}: TripSearchBarProps) {
  const [addingDate, setAddingDate] = useState(false);
  const [draftDate, setDraftDate] = useState("");

  const openAddDate = () => {
    setDraftDate(playDate);
    setAddingDate(true);
  };

  const commitDraftDate = (iso?: string) => {
    const target = iso || draftDate;
    if (!target) return;
    onAddDate(target);
    setDraftDate("");
  };

  return (
    <section className="search-panel" aria-label="Plan a golf round">
      <form
        className="search-grid"
        onSubmit={(e) => {
          e.preventDefault();
          if (!loading && courseName.trim().length >= 2) onSubmit();
        }}
      >
        <div className="field">
          <label htmlFor="input-course-name">Golf Course</label>
          <input
            id="input-course-name"
            type="text"
            placeholder="e.g. Old Course at St Andrews"
            value={courseName}
            onChange={(e) => onChange("courseName", e.target.value)}
            required
          />
        </div>

        <div className="field">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <label htmlFor="input-play-date">Play Date</label>
            {playDates.length < 7 && !addingDate && (
              <button
                id="btn-add-date"
                type="button"
                className="link-action"
                onClick={openAddDate}
                title="Add any additional play date to compare weather"
              >
                <Plus size={11} /> Add date
              </button>
            )}
          </div>
          <EuDateInput
            id="input-play-date"
            value={playDate}
            onChange={(iso) => onChange("playDate", iso)}
            required
          />
        </div>

        <div className="field">
          <label htmlFor="input-hotel">Hotel / Starting Point</label>
          <input
            id="input-hotel"
            type="text"
            placeholder="Optional (redacted in logs)"
            value={hotelLocation}
            onChange={(e) => onChange("hotelLocation", e.target.value)}
          />
        </div>

        <div className="field">
          <label htmlFor="input-tee-time">Target Tee Time</label>
          <input
            id="input-tee-time"
            type="time"
            value={preferredTeeTime}
            onChange={(e) => onChange("preferredTeeTime", e.target.value)}
          />
        </div>

        <div className="field">
          <label htmlFor="input-warmup">Warmup (min)</label>
          <input
            id="input-warmup"
            type="number"
            min={0}
            max={180}
            step={5}
            value={warmupMinutes}
            onChange={(e) => onChange("warmupMinutes", Number(e.target.value))}
          />
        </div>

        <button
          id="btn-prepare-dossier"
          type="submit"
          className="btn btn-primary"
          disabled={loading || courseName.trim().length < 2}
        >
          {loading ? <Loader2 size={15} className="spin" /> : <Search size={15} />}
          {loading ? "Researching…" : "Prepare Dossier"}
        </button>
      </form>

      {(addingDate || playDates.length > 1) && (
        <div className="date-chips-row" aria-label="Selected play dates">
          <span className="section-sub">
            {playDates.length > 1
              ? `Comparing ${playDates.length} dates:`
              : "Pick another date to compare:"}
          </span>

          {playDates.map((d) => (
            <span key={d} className="date-chip mono">
              {formatEuDate(d)}
              {playDates.length > 1 && (
                <button
                  type="button"
                  className="date-chip-remove"
                  aria-label={`Remove ${formatEuDate(d)}`}
                  onClick={() => onRemoveDate(d)}
                >
                  <X size={11} />
                </button>
              )}
            </span>
          ))}

          {addingDate && playDates.length < 7 && (
            <div className="add-date-inline">
              <div style={{ width: "148px" }}>
                <EuDateInput
                  id="input-extra-play-date"
                  value={draftDate}
                  onChange={(iso) => setDraftDate(iso)}
                />
              </div>
              <button
                id="btn-confirm-add-date"
                type="button"
                className="btn btn-secondary btn-sm"
                disabled={!draftDate || playDates.includes(draftDate)}
                onClick={() => commitDraftDate()}
              >
                <Plus size={13} /> Add
              </button>
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                onClick={() => setAddingDate(false)}
              >
                Done
              </button>
            </div>
          )}

          {!addingDate && playDates.length > 1 && playDates.length < 7 && (
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              onClick={openAddDate}
            >
              <Plus size={13} /> Add date
            </button>
          )}
        </div>
      )}

      <div className="search-footnote">
        <span>
          Five specialist agents gather strictly public data in parallel (Google Search, Open-Meteo,
          OpenStreetMap / OSRM).
        </span>
        <span>Hotel addresses are scrubbed before logging or saving.</span>
      </div>
    </section>
  );
}
