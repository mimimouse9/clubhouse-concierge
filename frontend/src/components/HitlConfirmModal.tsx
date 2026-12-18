import { useState } from "react";
import { Download, ExternalLink, Loader2 } from "lucide-react";
import type { BookingHoldRecord, BookingHoldRequest } from "../types";
import { EuDateInput } from "./EuDateInput";

interface HitlConfirmModalProps {
  initial: BookingHoldRequest;
  onClose: () => void;
  onConfirm: (payload: BookingHoldRequest) => Promise<BookingHoldRecord>;
}

export function HitlConfirmModal({ initial, onClose, onConfirm }: HitlConfirmModalProps) {
  const [form, setForm] = useState<BookingHoldRequest>(initial);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [created, setCreated] = useState<BookingHoldRecord | null>(null);

  const handleConfirm = async () => {
    setSubmitting(true);
    setError("");
    try {
      const record = await onConfirm(form);
      setCreated(record);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create booking hold.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="modal-wrap" role="dialog" aria-modal="true" aria-labelledby="modal-hitl-title">
      <div className="modal">
        <h2 id="modal-hitl-title">
          {created ? "Calendar Hold Created" : "Confirm Tee-Time Hold"}
        </h2>

        {created ? (
          <>
            <p style={{ margin: 0, color: "var(--ink-secondary)" }}>{created.handoff_message}</p>
            <div className="honesty-note">{created.payment_disclaimer}</div>
            <div className="modal-actions">
              {created.request.booking_url && (
                <a
                  href={created.request.booking_url}
                  target="_blank"
                  rel="noreferrer"
                  className="btn btn-secondary"
                  style={{ textDecoration: "none" }}
                >
                  Open Booking Site <ExternalLink size={14} />
                </a>
              )}
              <a
                href={created.ics_download_path}
                download
                className="btn btn-primary"
                style={{ textDecoration: "none" }}
              >
                <Download size={14} /> Download .ics
              </a>
              <button type="button" className="btn btn-ghost" onClick={onClose}>
                Done
              </button>
            </div>
          </>
        ) : (
          <>
            <div className="honesty-note">
              <strong>Human-in-the-Loop Confirmation:</strong> This creates a personal calendar hold
              and downloadable <code>.ics</code> invite. No payment is charged and no live tee time
              is reserved directly with the course.
            </div>

            <div className="kv-item">
              <dt>Course</dt>
              <dd style={{ fontWeight: 600 }}>{form.course_name}</dd>
            </div>

            <div className="form-grid-2">
              <div className="field">
                <label htmlFor="hold-date">Play Date</label>
                <EuDateInput
                  id="hold-date"
                  value={form.play_date}
                  onChange={(iso) => setForm({ ...form, play_date: iso })}
                />
              </div>
              <div className="field">
                <label htmlFor="hold-time">Tee Time</label>
                <input
                  id="hold-time"
                  type="time"
                  value={form.tee_time}
                  onChange={(e) => setForm({ ...form, tee_time: e.target.value })}
                />
              </div>
              <div className="field">
                <label htmlFor="hold-players">Players</label>
                <select
                  id="hold-players"
                  value={form.players}
                  onChange={(e) => setForm({ ...form, players: Number(e.target.value) })}
                >
                  {[1, 2, 3, 4].map((n) => (
                    <option key={n} value={n}>
                      {n} {n === 1 ? "Golfer" : "Golfers"}
                    </option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label htmlFor="hold-fee">Published Fee</label>
                <input
                  id="hold-fee"
                  type="text"
                  value={form.estimated_green_fee}
                  onChange={(e) => setForm({ ...form, estimated_green_fee: e.target.value })}
                />
              </div>
            </div>

            <div className="field">
              <label htmlFor="hold-notes">Notes (optional — do not enter card details)</label>
              <textarea
                id="hold-notes"
                rows={2}
                value={form.notes}
                onChange={(e) => setForm({ ...form, notes: e.target.value })}
              />
            </div>

            {error && <div className="error-banner" style={{ margin: 0 }}>{error}</div>}

            <div className="modal-actions">
              <button type="button" className="btn btn-secondary" onClick={onClose} disabled={submitting}>
                Cancel
              </button>
              <button
                id="btn-confirm-hold"
                type="button"
                className="btn btn-primary"
                onClick={handleConfirm}
                disabled={submitting}
              >
                {submitting && <Loader2 size={14} className="spin" />}
                Confirm &amp; Create Hold
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
