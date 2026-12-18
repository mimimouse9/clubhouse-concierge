import { useEffect, useRef, useState } from "react";
import L from "leaflet";
import { ExternalLink } from "lucide-react";
import type { CoordinatePoint } from "../types";

interface CourseMapProps {
  courseName: string;
  location: string;
  coordinates?: CoordinatePoint | null;
  courseMapUrl?: string;
}

export function CourseMap({ courseName, location, coordinates, courseMapUrl }: CourseMapProps) {
  const [layerMode, setLayerMode] = useState<"satellite" | "street">("satellite");
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const tileRef = useRef<L.TileLayer | null>(null);

  useEffect(() => {
    if (!coordinates || !containerRef.current) return;

    if (mapRef.current) {
      mapRef.current.remove();
      mapRef.current = null;
      tileRef.current = null;
    }

    const center: [number, number] = [coordinates.latitude, coordinates.longitude];
    const map = L.map(containerRef.current, { scrollWheelZoom: false }).setView(center, 15);
    mapRef.current = map;

    L.circleMarker(center, {
      radius: 8,
      color: "#ffffff",
      fillColor: "#204032",
      fillOpacity: 1,
      weight: 2.5,
    })
      .addTo(map)
      .bindPopup(`<strong>${courseName}</strong><br/>${location}`);

    return () => {
      map.remove();
      mapRef.current = null;
      tileRef.current = null;
    };
  }, [coordinates, courseName, location]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    if (tileRef.current) {
      map.removeLayer(tileRef.current);
      tileRef.current = null;
    }

    const tile =
      layerMode === "satellite"
        ? L.tileLayer(
            "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
            {
              attribution: "Tiles &copy; Esri — Source: Esri, Maxar, Earthstar Geographics",
              maxZoom: 19,
            }
          )
        : L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
            attribution: "&copy; OpenStreetMap contributors",
            maxZoom: 19,
          });

    tile.addTo(map);
    tileRef.current = tile;
  }, [layerMode, coordinates]);

  if (!coordinates && !courseMapUrl) return null;

  const googleSatUrl = coordinates
    ? `https://www.google.com/maps/@?api=1&map_action=map&center=${coordinates.latitude.toFixed(5)},${coordinates.longitude.toFixed(5)}&zoom=15&basemap=satellite`
    : "";

  return (
    <article className="section-card col-12" aria-labelledby="heading-course-map">
      <div className="section-head">
        <div>
          <h2 id="heading-course-map">Course Map &amp; Aerial Layout</h2>
        </div>
        <div className="map-head-actions">
          {coordinates && (
            <div className="map-toggle" role="group" aria-label="Map layer">
              <button
                type="button"
                className={layerMode === "satellite" ? "active" : ""}
                onClick={() => setLayerMode("satellite")}
              >
                Satellite
              </button>
              <button
                type="button"
                className={layerMode === "street" ? "active" : ""}
                onClick={() => setLayerMode("street")}
              >
                Street
              </button>
            </div>
          )}
          {courseMapUrl && (
            <a
              href={courseMapUrl}
              target="_blank"
              rel="noreferrer"
              className="btn btn-secondary btn-sm"
              style={{ textDecoration: "none" }}
            >
              Official Course Map <ExternalLink size={12} />
            </a>
          )}
          {googleSatUrl && (
            <a
              href={googleSatUrl}
              target="_blank"
              rel="noreferrer"
              className="btn btn-ghost btn-sm"
              style={{ textDecoration: "none" }}
            >
              Open Full Satellite <ExternalLink size={12} />
            </a>
          )}
        </div>
      </div>

      {coordinates ? (
        <div
          ref={containerRef}
          className="map-frame map-frame-tall"
          aria-label={`Aerial course map of ${courseName}`}
        />
      ) : (
        <p style={{ margin: 0, color: "var(--ink-secondary)" }}>
          Coordinates were not resolved for an embedded map. Use the official course map link above.
        </p>
      )}
    </article>
  );
}
