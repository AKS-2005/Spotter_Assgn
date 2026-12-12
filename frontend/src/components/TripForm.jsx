import { useState } from "react";

function getDefaultLocalDateTime() {
  const now = new Date();
  now.setMinutes(now.getMinutes() - now.getTimezoneOffset());
  return now.toISOString().slice(0, 16);
}

export default function TripForm({ onSubmit, loading }) {
  const [origin, setOrigin] = useState("Chicago, IL");
  const [destination, setDestination] = useState("Kansas City, MO");
  const [departureTime, setDepartureTime] = useState(getDefaultLocalDateTime);
  const [loadWeight, setLoadWeight] = useState("35000");
  const [intervalMiles, setIntervalMiles] = useState("25");

  const handleSubmit = (e) => {
    e.preventDefault();
    onSubmit({
      origin: origin.trim(),
      destination: destination.trim(),
      departure_time: new Date(departureTime).toISOString(),
      load_weight: Number(loadWeight),
      interval_miles: Number(intervalMiles),
    });
  };

  return (
    <form className="trip-form" onSubmit={handleSubmit}>
      <div className="field">
        <label htmlFor="origin">Origin</label>
        <input
          id="origin"
          type="text"
          value={origin}
          onChange={(e) => setOrigin(e.target.value)}
          placeholder="City, State or lat, lng"
          required
        />
      </div>

      <div className="field">
        <label htmlFor="destination">Destination</label>
        <input
          id="destination"
          type="text"
          value={destination}
          onChange={(e) => setDestination(e.target.value)}
          placeholder="City, State or lat, lng"
          required
        />
      </div>

      <div className="field-row">
        <div className="field">
          <label htmlFor="departure">Departure</label>
          <input
            id="departure"
            type="datetime-local"
            value={departureTime}
            onChange={(e) => setDepartureTime(e.target.value)}
            required
          />
        </div>

        <div className="field">
          <label htmlFor="weight">Load Weight (lb)</label>
          <input
            id="weight"
            type="number"
            min="0"
            max="200000"
            step="500"
            value={loadWeight}
            onChange={(e) => setLoadWeight(e.target.value)}
            required
          />
        </div>

        <div className="field">
          <label htmlFor="interval">Sample Interval</label>
          <select
            id="interval"
            value={intervalMiles}
            onChange={(e) => setIntervalMiles(e.target.value)}
          >
            <option value="10">Every 10 mi</option>
            <option value="25">Every 25 mi</option>
            <option value="50">Every 50 mi</option>
          </select>
        </div>
      </div>

      <button type="submit" className="submit-btn" disabled={loading}>
        {loading ? "Analyzing Routes & Weather..." : "Find Safest Route"}
      </button>
    </form>
  );
}
