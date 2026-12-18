import { CalendarPlus, ExternalLink } from "lucide-react";
import type { BookingBrief, BookingOption } from "../types";

interface BookingOptionsProps {
  booking: BookingBrief;
  onRequestHold: (option?: BookingOption) => void;
}

export function BookingOptions({ booking, onRequestHold }: BookingOptionsProps) {
  return (
    <article className="section-card col-6" aria-labelledby="heading-booking">
      <div className="section-head">
        <h2 id="heading-booking">Tee Times &amp; Published Fees</h2>
        <button
          id="btn-hold-tee-time"
          type="button"
          className="btn btn-primary btn-sm"
          onClick={() => onRequestHold(booking.options[0])}
        >
          <CalendarPlus size={14} />
          Hold Tee Time
        </button>
      </div>

      <div className="honesty-note">{booking.honesty_notice}</div>

      <dl className="kv-grid" style={{ margin: 0 }}>
        <div className="kv-item">
          <dt>Booking Window</dt>
          <dd>{booking.booking_window}</dd>
        </div>
        <div className="kv-item">
          <dt>Handicap Policy</dt>
          <dd>{booking.handicap_requirement}</dd>
        </div>
        <div className="kv-item">
          <dt>Pro Shop Phone</dt>
          <dd className="mono" style={{ fontSize: "0.84rem" }}>
            {booking.pro_shop_phone}
          </dd>
        </div>
        <div className="kv-item">
          <dt>Booking Email</dt>
          <dd style={{ fontSize: "0.84rem", wordBreak: "break-word" }}>
            {booking.pro_shop_email}
          </dd>
        </div>
      </dl>

      <div className="booking-list">
        {booking.options.length === 0 ? (
          <p className="section-sub">
            No published green-fee tiers were indexed. Contact the pro shop directly to confirm
            current rates and visitor access.
          </p>
        ) : (
          booking.options.map((opt, idx) => (
            <div key={`${opt.channel_name}-${idx}`} className="booking-row">
              <div>
                <div style={{ fontWeight: 600, fontSize: "0.92rem" }}>{opt.channel_name}</div>
                <div style={{ fontSize: "0.84rem", color: "var(--ink-secondary)" }}>
                  {opt.rate_label}
                </div>
                {opt.includes_notes && <div className="section-sub">{opt.includes_notes}</div>}
                <div className="section-sub" style={{ marginTop: "0.2rem" }}>
                  {opt.availability_note}
                </div>
              </div>
              <div style={{ display: "flex", flexDirection: "column", alignItems: "flex-end", gap: "0.4rem" }}>
                <div className="booking-price">{opt.published_price}</div>
                <div style={{ display: "flex", gap: "0.35rem" }}>
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => onRequestHold(opt)}
                  >
                    Hold
                  </button>
                  {opt.booking_url && (
                    <a
                      href={opt.booking_url}
                      target="_blank"
                      rel="noreferrer"
                      className="btn btn-ghost btn-sm"
                      style={{ textDecoration: "none" }}
                    >
                      Check <ExternalLink size={12} />
                    </a>
                  )}
                </div>
              </div>
            </div>
          ))
        )}
      </div>

      {booking.citations.length > 0 && (
        <div className="citations">
          <span>Sources:</span>
          {booking.citations.slice(0, 5).map((cite) => (
            <a key={cite.url} href={cite.url} target="_blank" rel="noreferrer">
              {cite.title}
            </a>
          ))}
        </div>
      )}
    </article>
  );
}
