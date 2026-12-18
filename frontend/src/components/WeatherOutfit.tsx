import { useEffect, useMemo, useState } from "react";
import { Sun, Sunrise, Sunset } from "lucide-react";
import type { WeatherOutfitBrief } from "../types";
import { formatEuDate } from "../utils/formatDate";

function computeDaylight(sunrise: string, sunset: string): string {
  const s = /^(\d{1,2}):(\d{2})/.exec(sunrise || "");
  const e = /^(\d{1,2}):(\d{2})/.exec(sunset || "");
  if (!s || !e) return "";
  const diff = Number(e[1]) * 60 + Number(e[2]) - (Number(s[1]) * 60 + Number(s[2]));
  if (diff <= 0) return "";
  return `${Math.floor(diff / 60)}h ${String(diff % 60).padStart(2, "0")}m`;
}

interface WeatherOutfitProps {
  weather: WeatherOutfitBrief;
  weatherByDate?: WeatherOutfitBrief[];
}

function findBestDate(forecasts: WeatherOutfitBrief[]): string {
  const live = forecasts.filter((f) => f.data_mode === "forecast");
  if (live.length < 2) return "";
  const sorted = [...live].sort((a, b) => {
    const rainDiff =
      (a.precipitation_probability_max_pct ?? 100) -
      (b.precipitation_probability_max_pct ?? 100);
    if (rainDiff !== 0) return rainDiff;
    return (a.wind_speed_max_kmh ?? 100) - (b.wind_speed_max_kmh ?? 100);
  });
  return sorted[0].target_date;
}

export function WeatherOutfit({ weather, weatherByDate }: WeatherOutfitProps) {
  const forecasts = useMemo(
    () => (weatherByDate && weatherByDate.length > 0 ? weatherByDate : [weather]),
    [weather, weatherByDate]
  );
  const [selectedDate, setSelectedDate] = useState(forecasts[0].target_date);

  useEffect(() => {
    setSelectedDate(forecasts[0].target_date);
  }, [forecasts]);

  const active =
    forecasts.find((f) => f.target_date === selectedDate) ?? forecasts[0];
  const bestDate = useMemo(() => findBestDate(forecasts), [forecasts]);

  return (
    <article className="section-card col-5" aria-labelledby="heading-weather">
      <div className="section-head">
        <h2 id="heading-weather">Weather &amp; Attire</h2>
        <span className="section-sub mono">
          {forecasts.length > 1
            ? `${forecasts.length} dates`
            : formatEuDate(active.target_date)}
        </span>
      </div>

      {forecasts.length > 1 && (
        <div className="weather-tabs" role="tablist" aria-label="Compare forecast dates">
          {forecasts.map((fw) => {
            const isActive = fw.target_date === active.target_date;
            const isBest = fw.target_date === bestDate;
            return (
              <button
                key={fw.target_date}
                type="button"
                role="tab"
                aria-selected={isActive}
                className={`weather-tab ${isActive ? "active" : ""}`}
                onClick={() => setSelectedDate(fw.target_date)}
              >
                <div style={{ display: "flex", justifyContent: "space-between", width: "100%", gap: "0.3rem" }}>
                  <strong className="mono">{formatEuDate(fw.target_date).slice(0, 5)}</strong>
                  {isBest && <span className="weather-tab-best">Best</span>}
                </div>
                {fw.data_mode === "forecast" ? (
                  <span className="mono" style={{ fontSize: "0.72rem" }}>
                    {Math.round(fw.temp_max_c ?? 0)}° · {fw.precipitation_probability_max_pct ?? 0}%
                  </span>
                ) : (
                  <span style={{ fontSize: "0.7rem", color: "var(--ink-muted)" }}>
                    {fw.data_mode === "outside_forecast_window" ? ">15d out" : "Unavailable"}
                  </span>
                )}
              </button>
            );
          })}
        </div>
      )}

      <p style={{ margin: 0, color: "var(--ink-secondary)" }}>{active.summary}</p>

      {active.data_mode === "forecast" && (
        <>
          <div className="stat-strip" style={{ gridTemplateColumns: "repeat(3, 1fr)" }}>
            <div className="stat-cell">
              <div className="stat-label">Temp</div>
              <div className="stat-value mono" style={{ fontSize: "1.2rem" }}>
                {active.temp_min_c ?? "—"}° / {active.temp_max_c ?? "—"}°C
              </div>
            </div>
            <div className="stat-cell">
              <div className="stat-label">Rain</div>
              <div className="stat-value mono" style={{ fontSize: "1.2rem" }}>
                {active.precipitation_probability_max_pct ?? 0}%
              </div>
            </div>
            <div className="stat-cell">
              <div className="stat-label">Peak Wind</div>
              <div className="stat-value mono" style={{ fontSize: "1.2rem" }}>
                {active.wind_speed_max_kmh ?? 0} km/h
              </div>
            </div>
          </div>

          {active.windows.length > 0 && (
            <div className="weather-windows">
              {active.windows.map((w) => (
                <div key={w.label} className="window-row">
                  <strong>{w.label.split(" ")[0]}</strong>
                  <span className="mono">{w.temp_c}°C</span>
                  <span className="mono">{w.precipitation_probability_pct}% rain</span>
                  <span className="mono">{w.wind_kmh} km/h</span>
                  <span style={{ color: "var(--ink-muted)", fontSize: "0.78rem" }}>
                    {w.condition}
                  </span>
                </div>
              ))}
            </div>
          )}

          {(active.sunrise || active.sunset || active.uv_index_max !== null) && (
            <div className="sun-strip">
              {active.sunrise && (
                <div className="sun-cell">
                  <Sunrise size={15} />
                  <div>
                    <div className="stat-label">Sunrise</div>
                    <div className="mono" style={{ fontSize: "0.95rem", fontWeight: 500 }}>
                      {active.sunrise.slice(0, 5)}
                    </div>
                  </div>
                </div>
              )}
              {active.sunset && (
                <div className="sun-cell">
                  <Sunset size={15} />
                  <div>
                    <div className="stat-label">Sunset</div>
                    <div className="mono" style={{ fontSize: "0.95rem", fontWeight: 500 }}>
                      {active.sunset.slice(0, 5)}
                    </div>
                  </div>
                </div>
              )}
              {(computeDaylight(active.sunrise, active.sunset) || active.uv_index_max !== null) && (
                <div className="sun-cell">
                  <Sun size={15} />
                  <div>
                    <div className="stat-label">
                      {computeDaylight(active.sunrise, active.sunset) ? "Daylight" : "Max UV"}
                    </div>
                    <div className="mono" style={{ fontSize: "0.95rem", fontWeight: 500 }}>
                      {computeDaylight(active.sunrise, active.sunset) || active.uv_index_max}
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}
        </>
      )}

      <div>
        <div className="stat-label" style={{ marginBottom: "0.4rem" }}>
          What to Wear
        </div>
        <ul className="bullet-list">
          {active.outfit_recommendations.map((tip, idx) => (
            <li key={idx}>{tip}</li>
          ))}
        </ul>
      </div>

      {active.packing_checklist.length > 0 && (
        <div>
          <div className="stat-label" style={{ marginBottom: "0.4rem" }}>
            Bag Checklist
          </div>
          <div className="packing-list">
            {active.packing_checklist.map((item) => (
              <span key={item} className="packing-item">
                {item}
              </span>
            ))}
          </div>
        </div>
      )}

      <div className="citations">
        <span>Source: {active.source}</span>
      </div>
    </article>
  );
}
