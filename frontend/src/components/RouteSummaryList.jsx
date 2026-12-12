function formatDuration(minutes) {
  const totalMins = Math.round(minutes);
  const hrs = Math.floor(totalMins / 60);
  const mins = totalMins % 60;
  return hrs > 0 ? `${hrs}h ${mins}m` : `${mins}m`;
}

export default function RouteSummaryList({ routes, selectedRouteId, onSelectRoute }) {
  if (!routes || routes.length === 0) {
    return null;
  }

  return (
    <div className="route-list">
      <h2>Route Alternatives ({routes.length})</h2>
      {routes.map((route) => {
        const s = route.summary;
        const isSelected = route.id === selectedRouteId;
        return (
          <div
            key={route.id}
            className={`route-card ${isSelected ? "selected" : ""}`}
            onClick={() => onSelectRoute(route.id)}
          >
            <div className="route-card-header">
              <div>
                <strong>
                  #{route.rank} {route.name}
                </strong>
                {route.is_recommended && (
                  <span className="badge badge-recommended">Recommended</span>
                )}
              </div>
              <span className={`badge badge-${s.max_risk_level.toLowerCase().replace(" ", "-")}`}>
                Max: {s.max_risk_level}
              </span>
            </div>

            {s.has_no_travel && (
              <div className="no-travel-warning">
                Warning: {s.no_travel_miles} mi rated No Travel for this load.
              </div>
            )}

            <div className="route-stats">
              <div>
                <span className="stat-label">Distance</span>
                <span className="stat-val">{route.distance_miles} mi</span>
              </div>
              <div>
                <span className="stat-label">Travel Time</span>
                <span className="stat-val">{formatDuration(route.duration_minutes)}</span>
              </div>
              <div>
                <span className="stat-label">Severe</span>
                <span className="stat-val">{s.severe_miles} mi</span>
              </div>
              <div>
                <span className="stat-label">High</span>
                <span className="stat-val">{s.high_miles} mi</span>
              </div>
              <div>
                <span className="stat-label">Avg Risk</span>
                <span className="stat-val">{s.avg_risk} / 5</span>
              </div>
              <div>
                <span className="stat-label">Checkpoints</span>
                <span className="stat-val">{route.checkpoints.length}</span>
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
}
