import { useEffect, useMemo, useRef, useState } from "react";
import L from "leaflet";
import { ExternalLink } from "lucide-react";
import type { DriveLogistics as DriveLogisticsType } from "../types";

interface DriveLogisticsProps {
  drive: DriveLogisticsType;
}

function subtractMinutes(hhmm: string, totalMinutes: number): string {
  const parts = hhmm.split(":");
  if (parts.length !== 2) return "";
  const h = Number(parts[0]);
  const m = Number(parts[1]);
  if (Number.isNaN(h) || Number.isNaN(m)) return "";
  let total = (h * 60 + m - totalMinutes) % (24 * 60);
  if (total < 0) total += 24 * 60;
  const outH = String(Math.floor(total / 60)).padStart(2, "0");
  const outM = String(total % 60).padStart(2, "0");
  return `${outH}:${outM}`;
}

export function DriveLogistics({ drive }: DriveLogisticsProps) {
  const mapElRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const [teeTime, setTeeTime] = useState(drive.preferred_tee_time || "09:00");
  const [warmup, setWarmup] = useState(drive.warmup_minutes || 45);
  const [buffer, setBuffer] = useState(drive.recommended_buffer_minutes || 15);

  useEffect(() => {
    setTeeTime(drive.preferred_tee_time || "09:00");
    setWarmup(drive.warmup_minutes || 45);
    setBuffer(drive.recommended_buffer_minutes || 15);
  }, [drive.preferred_tee_time, drive.warmup_minutes, drive.recommended_buffer_minutes]);

  const computedDeparture = useMemo(() => {
    if (!drive.duration_minutes || !teeTime) return "";
    return subtractMinutes(teeTime, drive.duration_minutes + warmup + buffer);
  }, [drive.duration_minutes, teeTime, warmup, buffer]);

  useEffect(() => {
    if (drive.status !== "ok" || !mapElRef.current || !drive.origin_coords || !drive.destination_coords) {
      return;
    }

    if (mapRef.current) {
      mapRef.current.remove();
      mapRef.current = null;
    }

    const origin: [number, number] = [drive.origin_coords.latitude, drive.origin_coords.longitude];
    const dest: [number, number] = [
      drive.destination_coords.latitude,
      drive.destination_coords.longitude,
    ];

    const map = L.map(mapElRef.current, { scrollWheelZoom: false });
    mapRef.current = map;

    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 18,
    }).addTo(map);

    const startMarker = L.circleMarker(origin, {
      radius: 7,
      color: "#204032",
      fillColor: "#a27b3f",
      fillOpacity: 1,
      weight: 2,
    })
      .addTo(map)
      .bindPopup("Hotel / Start");

    const endMarker = L.circleMarker(dest, {
      radius: 7,
      color: "#ffffff",
      fillColor: "#204032",
      fillOpacity: 1,
      weight: 2,
    })
      .addTo(map)
      .bindPopup(drive.destination_label || "Golf Course");

    const points = drive.route_geometry.length >= 2 ? drive.route_geometry : [origin, dest];
    const line = L.polyline(points, {
      color: "#204032",
      weight: 3.5,
      opacity: 0.88,
    }).addTo(map);

    const group = L.featureGroup([startMarker, endMarker, line]);
    map.fitBounds(group.getBounds().pad(0.18));

    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, [drive]);

  return (
    <article className="section-card col-6" aria-labelledby="heading-drive">
      <div className="section-head">
        <h2 id="heading-drive">Drive &amp; Departure</h2>
        {drive.status === "ok" && (
          <span className="section-sub mono">
            {drive.distance_km} km · {drive.duration_minutes} min
          </span>
        )}
      </div>

      {drive.status !== "ok" ? (
        <p style={{ margin: 0, color: "var(--ink-secondary)" }}>
          {drive.notes ||
            "Enter your hotel or starting location in the search bar above to calculate the driving route, view it on the map, and compute when to leave."}
        </p>
      ) : (
        <>
          <div ref={mapElRef} className="map-frame" aria-label="Driving route map" />

          <div className="departure-bar">
            <div className="field">
              <label htmlFor="calc-tee-time">Tee Time</label>
              <input
                id="calc-tee-time"
                type="time"
                value={teeTime}
                onChange={(e) => setTeeTime(e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="calc-warmup">Warmup + Buffer</label>
              <select
                id="calc-warmup"
                value={`${warmup}-${buffer}`}
                onChange={(e) => {
                  const [w, b] = e.target.value.split("-").map(Number);
                  setWarmup(w);
                  setBuffer(b);
                }}
              >
                <option value="30-10">30m + 10m</option>
                <option value="45-15">45m + 15m</option>
                <option value="60-15">60m + 15m</option>
                <option value="60-25">60m + 25m</option>
              </select>
            </div>
            <div>
              <div className="stat-label">Leave Hotel By</div>
              <div className="stat-value mono" style={{ color: "var(--bg-pine)" }}>
                {computedDeparture || "—"}
              </div>
            </div>
          </div>

          <p style={{ margin: 0, fontSize: "0.85rem", color: "var(--ink-secondary)" }}>
            {drive.notes}
          </p>

          <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
            {drive.google_maps_url && (
              <a
                href={drive.google_maps_url}
                target="_blank"
                rel="noreferrer"
                className="btn btn-secondary btn-sm"
                style={{ textDecoration: "none" }}
              >
                Open in Google Maps <ExternalLink size={12} />
              </a>
            )}
            {drive.osm_directions_url && (
              <a
                href={drive.osm_directions_url}
                target="_blank"
                rel="noreferrer"
                className="btn btn-ghost btn-sm"
                style={{ textDecoration: "none" }}
              >
                OpenStreetMap <ExternalLink size={12} />
              </a>
            )}
          </div>
        </>
      )}

      <div className="citations">
        <span>{drive.source}</span>
      </div>
    </article>
  );
}
