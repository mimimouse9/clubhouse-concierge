import { useState } from "react";
import { Loader2 } from "lucide-react";
import type { GolferProfile } from "../types";

interface ProfileModalProps {
  profile: GolferProfile;
  onClose: () => void;
  onSave: (profile: GolferProfile) => Promise<void>;
}

export function ProfileModal({ profile, onClose, onSave }: ProfileModalProps) {
  const [form, setForm] = useState<GolferProfile>(profile);
  const [saving, setSaving] = useState(false);

  const handleSave = async () => {
    setSaving(true);
    try {
      await onSave(form);
      onClose();
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="modal-wrap" role="dialog" aria-modal="true" aria-labelledby="modal-profile-title">
      <div className="modal">
        <h2 id="modal-profile-title">Golfer Preferences</h2>
        <p className="section-sub" style={{ margin: 0 }}>
          Saved asynchronously to memory. Free-text notes are scrubbed for PII (via Cloud DLP /
          regex redaction) before storage.
        </p>

        <div className="form-grid-2">
          <div className="field">
            <label htmlFor="prof-alias">Display Alias</label>
            <input
              id="prof-alias"
              type="text"
              value={form.display_alias}
              onChange={(e) => setForm({ ...form, display_alias: e.target.value })}
            />
          </div>
          <div className="field">
            <label htmlFor="prof-hcp">Handicap Index</label>
            <input
              id="prof-hcp"
              type="number"
              step="0.1"
              min={-10}
              max={54}
              placeholder="Optional"
              value={form.handicap_index ?? ""}
              onChange={(e) =>
                setForm({
                  ...form,
                  handicap_index: e.target.value === "" ? null : Number(e.target.value),
                })
              }
            />
          </div>
          <div className="field">
            <label htmlFor="prof-mobility">Mobility</label>
            <select
              id="prof-mobility"
              value={form.mobility_preference}
              onChange={(e) =>
                setForm({
                  ...form,
                  mobility_preference: e.target.value as GolferProfile["mobility_preference"],
                })
              }
            >
              <option value="walking">Walking</option>
              <option value="pull_trolley">Pull / Push Trolley</option>
              <option value="buggy_cart">Buggy / Golf Cart</option>
              <option value="caddie">Caddie</option>
              <option value="no_preference">No Preference</option>
            </select>
          </div>
          <div className="field">
            <label htmlFor="prof-outfit">Outfit Sensitivity</label>
            <select
              id="prof-outfit"
              value={form.outfit_sensitivity}
              onChange={(e) =>
                setForm({
                  ...form,
                  outfit_sensitivity: e.target.value as GolferProfile["outfit_sensitivity"],
                })
              }
            >
              <option value="runs_cold">Runs Cold</option>
              <option value="balanced">Balanced</option>
              <option value="runs_warm">Runs Warm</option>
            </select>
          </div>
          <div className="field">
            <label htmlFor="prof-warmup">Default Warmup (min)</label>
            <input
              id="prof-warmup"
              type="number"
              min={0}
              max={180}
              step={5}
              value={form.preferred_warmup_minutes}
              onChange={(e) =>
                setForm({ ...form, preferred_warmup_minutes: Number(e.target.value) })
              }
            />
          </div>
          <div className="field">
            <label htmlFor="prof-currency">Currency (ISO)</label>
            <input
              id="prof-currency"
              type="text"
              maxLength={3}
              value={form.preferred_currency}
              onChange={(e) => setForm({ ...form, preferred_currency: e.target.value.toUpperCase() })}
            />
          </div>
        </div>

        <label style={{ display: "flex", alignItems: "center", gap: "0.5rem", fontSize: "0.88rem" }}>
          <input
            type="checkbox"
            checked={form.needs_club_rental}
            onChange={(e) => setForm({ ...form, needs_club_rental: e.target.checked })}
          />
          I usually need rental clubs when travelling
        </label>

        <div className="field">
          <label htmlFor="prof-notes">Playing Notes (no personal address, phone, or email)</label>
          <textarea
            id="prof-notes"
            rows={2}
            value={form.notes}
            onChange={(e) => setForm({ ...form, notes: e.target.value })}
          />
        </div>

        <div className="modal-actions">
          <button type="button" className="btn btn-secondary" onClick={onClose} disabled={saving}>
            Cancel
          </button>
          <button
            id="btn-save-profile"
            type="button"
            className="btn btn-primary"
            onClick={handleSave}
            disabled={saving}
          >
            {saving && <Loader2 size={14} className="spin" />}
            Save Preferences
          </button>
        </div>
      </div>
    </div>
  );
}
