import { X } from "lucide-react";
import type { TraceEvent } from "../types";

interface TraceDrawerProps {
  open: boolean;
  traceId: string;
  traces: TraceEvent[];
  onClose: () => void;
}

export function TraceDrawer({ open, traceId, traces, onClose }: TraceDrawerProps) {
  if (!open) return null;

  return (
    <>
      <div className="drawer-backdrop" onClick={onClose} />
      <aside className="drawer" aria-label="Agent observability trace">
        <div className="drawer-head">
          <div>
            <h2>Agent Trace</h2>
            <div className="section-sub mono">
              {traceId ? `trace_id: ${traceId.slice(0, 16)}…` : "No active trace yet"}
            </div>
          </div>
          <button
            id="btn-close-trace"
            type="button"
            className="btn btn-ghost btn-icon"
            onClick={onClose}
            aria-label="Close trace drawer"
          >
            <X size={18} />
          </button>
        </div>

        <div className="drawer-body">
          <p className="section-sub" style={{ margin: 0 }}>
            Shows ADK sub-agent routing, model selection (Flash vs. Pro), and intent-vs-outcome
            tool events. Sensitive fields are redacted prior to capture.
          </p>

          {traces.length === 0 ? (
            <p className="section-sub" style={{ marginTop: "1rem" }}>
              Run a course dossier or chat turn to inspect live execution events.
            </p>
          ) : (
            traces.map((ev, idx) => (
              <div key={`${ev.timestamp}-${idx}`} className="trace-item">
                <div className="trace-item-head">
                  <strong style={{ fontSize: "0.82rem" }}>{ev.actor}</strong>
                  <span className={`status-label status-${ev.status}`}>
                    {ev.phase.replace("_", " ")}
                  </span>
                </div>
                <div style={{ color: "var(--ink-secondary)" }}>{ev.summary}</div>
                <div className="section-sub mono" style={{ marginTop: "0.2rem" }}>
                  {ev.model && `${ev.model}`}
                  {ev.model && ev.duration_ms !== null && " · "}
                  {ev.duration_ms !== null && `${ev.duration_ms} ms`}
                </div>
              </div>
            ))
          )}
        </div>
      </aside>
    </>
  );
}
