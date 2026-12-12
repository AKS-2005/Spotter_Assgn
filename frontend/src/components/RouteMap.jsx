import { useEffect, useRef, useState } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";

// leaflet.heat attaches to global L
window.L = L;
import "leaflet.heat";

const RISK_COLORS = {
  Low: "#16a34a",
  Moderate: "#eab308",
  High: "#f97316",
  Severe: "#dc2626",
  "No Travel": "#7f1d1d",
};

function formatEta(isoString) {
  return new Date(isoString).toLocaleString([], {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export default function RouteMap({ routes, selectedRouteId, heatmap }) {
  const mapContainerRef = useRef(null);
  const mapRef = useRef(null);
  const routeLayerRef = useRef(null);
  const checkpointLayerRef = useRef(null);
  const heatLayerRef = useRef(null);

  const [showHeatmap, setShowHeatmap] = useState(true);
  const [hourOffset, setHourOffset] = useState(0);

  // Initialize Leaflet map once
  useEffect(() => {
    if (mapRef.current) return;

    const map = L.map(mapContainerRef.current).setView([39.8283, -98.5795], 4);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 18,
    }).addTo(map);

    routeLayerRef.current = L.layerGroup().addTo(map);
    checkpointLayerRef.current = L.layerGroup().addTo(map);
    mapRef.current = map;

    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, []);

  // Reset slider to 0 when new heatmap data arrives
  useEffect(() => {
    setHourOffset(0);
  }, [heatmap]);

  // Draw routes and checkpoints when routes or selectedRouteId changes
  useEffect(() => {
    const map = mapRef.current;
    const routeLayer = routeLayerRef.current;
    const checkpointLayer = checkpointLayerRef.current;
    if (!map || !routeLayer || !checkpointLayer) return;

    routeLayer.clearLayers();
    checkpointLayer.clearLayers();

    if (!routes || routes.length === 0) return;

    const bounds = L.latLngBounds([]);

    // Draw unselected routes first so the selected route sits on top
    const ordered = [...routes].sort((a, b) =>
      a.id === selectedRouteId ? 1 : b.id === selectedRouteId ? -1 : 0
    );

    ordered.forEach((route) => {
      const isSelected = route.id === selectedRouteId;
      const polyline = L.polyline(route.coordinates, {
        color: isSelected ? "#1d4ed8" : "#64748b",
        weight: isSelected ? 5 : 3,
        opacity: isSelected ? 0.9 : 0.5,
        dashArray: isSelected ? null : "6, 6",
      });
      polyline.addTo(routeLayer);
      route.coordinates.forEach((coord) => bounds.extend(coord));

      if (isSelected) {
        route.checkpoints.forEach((cp) => {
          const color = RISK_COLORS[cp.risk_level] || "#16a34a";
          const marker = L.circleMarker([cp.lat, cp.lng], {
            radius: 6,
            color: "#ffffff",
            weight: 1.5,
            fillColor: color,
            fillOpacity: 0.95,
          });

          const reasonsHtml =
            cp.reasons && cp.reasons.length > 0
              ? `<br/><strong>Factors:</strong> ${cp.reasons.join(", ")}`
              : "";

          marker.bindPopup(
            `<div style="font-size:13px;line-height:1.4">
              <strong>Mile ${cp.distance_miles}</strong> &mdash; <strong>${cp.risk_level}</strong><br/>
              <strong>ETA:</strong> ${formatEta(cp.eta)}<br/>
              <strong>Wind:</strong> ${cp.weather.wind_mph} mph<br/>
              <strong>Rain:</strong> ${cp.weather.rain_in_hr} in/hr<br/>
              <strong>Snow:</strong> ${cp.weather.snow_in_hr} in/hr
              ${reasonsHtml}
            </div>`
          );
          marker.addTo(checkpointLayer);
        });
      }
    });

    if (bounds.isValid()) {
      map.fitBounds(bounds, { padding: [30, 30] });
    }
  }, [routes, selectedRouteId]);

  // Update heatmap layer when heatmap data, toggle, or slider hour changes
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    if (heatLayerRef.current) {
      map.removeLayer(heatLayerRef.current);
      heatLayerRef.current = null;
    }

    if (!showHeatmap || !heatmap || !heatmap.frames || heatmap.frames.length === 0) {
      return;
    }

    const frame = heatmap.frames[hourOffset] || [];
    heatLayerRef.current = L.heatLayer(frame, {
      radius: 28,
      blur: 20,
      maxZoom: 10,
      max: 1.0,
      gradient: {
        0.2: "#16a34a",
        0.45: "#eab308",
        0.7: "#f97316",
        0.9: "#dc2626",
        1.0: "#7f1d1d",
      },
    }).addTo(map);
  }, [heatmap, showHeatmap, hourOffset]);

  const currentForecastTime =
    heatmap?.timestamps?.[hourOffset] ? formatEta(heatmap.timestamps[hourOffset]) : null;

  return (
    <div className="map-wrapper">
      <div className="map-controls">
        <label className="heatmap-toggle">
          <input
            type="checkbox"
            checked={showHeatmap}
            onChange={(e) => setShowHeatmap(e.target.checked)}
          />
          Weather Risk Heatmap
        </label>

        {heatmap && heatmap.frames && heatmap.frames.length > 0 && (
          <div className="slider-group">
            <label htmlFor="forecast-slider">
              Forecast: <strong>+{hourOffset}h</strong>{" "}
              {currentForecastTime ? `(${currentForecastTime})` : ""}
            </label>
            <input
              id="forecast-slider"
              type="range"
              min="0"
              max={heatmap.frames.length - 1}
              value={hourOffset}
              onChange={(e) => setHourOffset(Number(e.target.value))}
              disabled={!showHeatmap}
            />
          </div>
        )}

        <div className="legend">
          {Object.entries(RISK_COLORS).map(([label, color]) => (
            <span key={label} className="legend-item">
              <span className="legend-dot" style={{ backgroundColor: color }} />
              {label}
            </span>
          ))}
        </div>
      </div>

      <div ref={mapContainerRef} className="leaflet-container-box" />
    </div>
  );
}
