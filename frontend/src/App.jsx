import { useState } from "react";
import { analyzeRoutes } from "./api";
import RouteMap from "./components/RouteMap";
import RouteSummaryList from "./components/RouteSummaryList";
import TripForm from "./components/TripForm";
import "./App.css";

export default function App() {
  const [result, setResult] = useState(null);
  const [selectedRouteId, setSelectedRouteId] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleAnalyze = async (payload) => {
    setLoading(true);
    setError("");
    try {
      const data = await analyzeRoutes(payload);
      setResult(data);
      const recommended = data.routes.find((r) => r.is_recommended) || data.routes[0];
      setSelectedRouteId(recommended ? recommended.id : null);
    } catch (err) {
      setError(err.message || "Something went wrong while analyzing routes.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="app-layout">
      <aside className="sidebar">
        <header className="app-header">
          <h1>Weather-Aware Truck Routing</h1>
          <p>Compare 3 routes by weather risk, load weight, and travel time.</p>
        </header>

        <TripForm onSubmit={handleAnalyze} loading={loading} />

        {error && <div className="error-banner">{error}</div>}

        {result && (
          <RouteSummaryList
            routes={result.routes}
            selectedRouteId={selectedRouteId}
            onSelectRoute={setSelectedRouteId}
          />
        )}
      </aside>

      <main className="map-panel">
        <RouteMap
          routes={result?.routes || []}
          selectedRouteId={selectedRouteId}
          heatmap={result?.heatmap || null}
        />
      </main>
    </div>
  );
}
