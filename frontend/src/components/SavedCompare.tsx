import { useEffect, useState } from "react";
import { Download, Loader2, Trash2 } from "lucide-react";
import type { CourseDossier } from "../types";
import { formatEuDate } from "../utils/formatDate";

interface SavedCompareProps {
  courses: CourseDossier[];
  onOpen: (dossier: CourseDossier) => void;
  onDelete: (dossierId: string) => void;
  onExportSinglePdf: (dossier: CourseDossier) => Promise<void>;
  onExportTripPdf: (dossiers: CourseDossier[], tripTitle: string) => Promise<void>;
}

function formatDatesCell(dossier: CourseDossier): string {
  const dates = dossier.target_dates && dossier.target_dates.length > 0
    ? dossier.target_dates
    : [dossier.target_date];
  if (dates.length === 1) return formatEuDate(dates[0]);
  if (dates.length === 2) return `${formatEuDate(dates[0])}, ${formatEuDate(dates[1])}`;
  return `${formatEuDate(dates[0])} – ${formatEuDate(dates[dates.length - 1])} (${dates.length})`;
}

export function SavedCompare({
  courses,
  onOpen,
  onDelete,
  onExportSinglePdf,
  onExportTripPdf,
}: SavedCompareProps) {
  const [selectedIds, setSelectedIds] = useState<Set<string>>(
    () => new Set(courses.map((c) => c.dossier_id))
  );
  const [tripTitle, setTripTitle] = useState("Golf Trip Dossier");
  const [exporting, setExporting] = useState(false);

  useEffect(() => {
    setSelectedIds((prev) => {
      const next = new Set<string>();
      for (const c of courses) {
        if (prev.size === 0 || prev.has(c.dossier_id)) {
          next.add(c.dossier_id);
        }
      }
      return next.size > 0 ? next : new Set(courses.map((c) => c.dossier_id));
    });
  }, [courses]);

  const toggleSelect = (id: string) => {
    setSelectedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const selectedCourses = courses.filter((c) => selectedIds.has(c.dossier_id));

  const handleExportTrip = async () => {
    if (selectedCourses.length === 0) return;
    setExporting(true);
    try {
      await onExportTripPdf(selectedCourses, tripTitle);
    } finally {
      setExporting(false);
    }
  };

  if (courses.length === 0) {
    return (
      <section className="empty-state" style={{ marginTop: "3rem" }}>
        <h1>No saved courses yet.</h1>
        <p>
          Research a golf course and click <strong>Save to Trip</strong> to compare holes, slope,
          facilities, published green fees, weather, and drive times side by side — or export them
          together as a single PDF.
        </p>
      </section>
    );
  }

  return (
    <section aria-labelledby="heading-saved">
      <div className="dossier-hero" style={{ marginBottom: "1.5rem" }}>
        <div>
          <div className="dossier-kicker">Trip Shortlist</div>
          <h1 id="heading-saved">Saved Courses &amp; Comparison</h1>
          <div className="dossier-meta-line">
            {courses.length} saved · {selectedCourses.length} selected for PDF export
          </div>
        </div>

        <div className="trip-export-bar">
          <input
            id="input-trip-title"
            type="text"
            className="trip-title-input"
            value={tripTitle}
            onChange={(e) => setTripTitle(e.target.value)}
            placeholder="Trip PDF title"
            aria-label="Trip PDF title"
          />
          <button
            id="btn-export-trip-pdf"
            type="button"
            className="btn btn-primary"
            disabled={exporting || selectedCourses.length === 0}
            onClick={handleExportTrip}
          >
            {exporting ? <Loader2 size={15} className="spin" /> : <Download size={15} />}
            {exporting
              ? "Exporting…"
              : selectedCourses.length === 1
                ? "Export Selected PDF"
                : `Export Trip PDF (${selectedCourses.length})`}
          </button>
        </div>
      </div>

      <div className="compare-table-wrap">
        <table className="compare-table">
          <thead>
            <tr>
              <th>Metric</th>
              {courses.map((c) => (
                <th key={c.dossier_id} style={{ minWidth: "220px" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", gap: "0.4rem", alignItems: "flex-start" }}>
                    <label style={{ display: "flex", alignItems: "flex-start", gap: "0.45rem", cursor: "pointer", textTransform: "none", letterSpacing: 0 }}>
                      <input
                        type="checkbox"
                        checked={selectedIds.has(c.dossier_id)}
                        onChange={() => toggleSelect(c.dossier_id)}
                        style={{ marginTop: "0.28rem" }}
                        aria-label={`Include ${c.course.course_name} in trip PDF`}
                      />
                      <button
                        type="button"
                        className="btn-ghost"
                        style={{
                          border: "none",
                          padding: 0,
                          textAlign: "left",
                          fontFamily: "var(--font-serif)",
                          fontSize: "1.18rem",
                          color: "var(--ink-primary)",
                        }}
                        onClick={() => onOpen(c)}
                      >
                        {c.course.course_name}
                      </button>
                    </label>
                    <div style={{ display: "flex", gap: "0.1rem" }}>
                      <button
                        type="button"
                        className="btn btn-ghost btn-icon"
                        title={`Export ${c.course.course_name} PDF`}
                        aria-label={`Export ${c.course.course_name} PDF`}
                        onClick={() => onExportSinglePdf(c)}
                      >
                        <Download size={14} />
                      </button>
                      <button
                        type="button"
                        className="btn btn-ghost btn-icon"
                        title={`Remove ${c.course.course_name}`}
                        aria-label={`Remove ${c.course.course_name}`}
                        onClick={() => onDelete(c.dossier_id)}
                      >
                        <Trash2 size={14} />
                      </button>
                    </div>
                  </div>
                  <div style={{ fontSize: "0.75rem", fontWeight: 400, textTransform: "none", letterSpacing: 0, marginTop: "0.2rem", paddingLeft: "1.35rem" }}>
                    {c.course.location}
                  </div>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            <tr>
              <th>Date(s)</th>
              {courses.map((c) => (
                <td key={c.dossier_id} className="mono">{formatDatesCell(c)}</td>
              ))}
            </tr>
            <tr>
              <th>Holes / Par</th>
              {courses.map((c) => (
                <td key={c.dossier_id} className="mono">
                  {c.course.holes ?? "—"} / {c.course.par ?? "—"}
                </td>
              ))}
            </tr>
            <tr>
              <th>Difficulty</th>
              {courses.map((c) => (
                <td key={c.dossier_id}>{c.course.difficulty_level}</td>
              ))}
            </tr>
            <tr>
              <th>Round Time</th>
              {courses.map((c) => (
                <td key={c.dossier_id}>{c.course.expected_round_duration}</td>
              ))}
            </tr>
            <tr>
              <th>Weather</th>
              {courses.map((c) => (
                <td key={c.dossier_id}>
                  {c.weather.data_mode === "forecast"
                    ? `${c.weather.temp_min_c}°–${c.weather.temp_max_c}°C, ${c.weather.precipitation_probability_max_pct ?? 0}% rain`
                    : c.weather.data_mode === "outside_forecast_window"
                      ? "Outside 16-day window"
                      : "Temporarily unavailable"}
                </td>
              ))}
            </tr>
            <tr>
              <th>Published Fee</th>
              {courses.map((c) => (
                <td key={c.dossier_id}>
                  {c.booking.options[0]?.published_price ?? "Confirm with pro shop"}
                </td>
              ))}
            </tr>
            <tr>
              <th>Drive</th>
              {courses.map((c) => (
                <td key={c.dossier_id} className="mono">
                  {c.drive.status === "ok"
                    ? `${c.drive.duration_minutes} min (${c.drive.distance_km} km)`
                    : "Not set"}
                </td>
              ))}
            </tr>
            <tr>
              <th>Verified Facilities</th>
              {courses.map((c) => (
                <td key={c.dossier_id}>
                  {c.course.facilities.filter((f) => f.availability === "available").length} /{" "}
                  {c.course.facilities.length} confirmed
                </td>
              ))}
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  );
}
