import math
import re
from datetime import datetime, timedelta, timezone

import requests
from django.conf import settings

from .risk import evaluate_checkpoint_risk

REQUEST_TIMEOUT = 15
USER_AGENT = "SpotterWeatherTruckRouting/1.0"


def haversine_miles(lat1, lon1, lat2, lon2):
    """Calculate great-circle distance in miles between two (lat, lng) points."""
    r = 3958.8
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    )
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def geocode_location(query):
    """Resolve a place name or 'lat, lng' string to {lat, lng, label}."""
    coord_match = re.match(
        r"^\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*$", query
    )
    if coord_match:
        lat = float(coord_match.group(1))
        lng = float(coord_match.group(2))
        return {"lat": lat, "lng": lng, "label": f"{lat:.4f}, {lng:.4f}"}

    url = f"{settings.NOMINATIM_BASE_URL}/search"
    resp = requests.get(
        url,
        params={"q": query, "format": "json", "limit": 1},
        headers={"User-Agent": USER_AGENT},
        timeout=REQUEST_TIMEOUT,
    )
    resp.raise_for_status()
    results = resp.json()
    if not results:
        raise ValueError(f"Could not geocode location: '{query}'")

    top = results[0]
    return {
        "lat": float(top["lat"]),
        "lng": float(top["lon"]),
        "label": top.get("display_name", query),
    }


def _query_osrm(waypoints):
    """Call OSRM route API for a list of {lat, lng} waypoints."""
    coords_str = ";".join(f"{p['lng']},{p['lat']}" for p in waypoints)
    url = f"{settings.OSRM_BASE_URL}/route/v1/driving/{coords_str}"
    resp = requests.get(
        url,
        params={
            "alternatives": "3" if len(waypoints) == 2 else "false",
            "overview": "full",
            "geometries": "geojson",
            "steps": "false",
        },
        headers={"User-Agent": USER_AGENT},
        timeout=REQUEST_TIMEOUT,
    )
    resp.raise_for_status()
    data = resp.json()
    if data.get("code") != "Ok" or not data.get("routes"):
        raise ValueError("Routing API did not return any valid routes.")
    return data["routes"]


def _format_osrm_route(raw_route, index):
    # OSRM GeoJSON returns [lng, lat]; convert to [lat, lng] for Leaflet.
    coords = [[c[1], c[0]] for c in raw_route["geometry"]["coordinates"]]
    return {
        "id": f"route-{index}",
        "name": f"Route {index}",
        "coordinates": coords,
        "distance_miles": round(raw_route["distance"] / 1609.344, 1),
        "duration_minutes": round(raw_route["duration"] / 60.0, 1),
    }


def fetch_route_alternatives(origin, destination):
    """
    Fetch up to 3 distinct driving route alternatives from OSRM.
    If OSRM returns fewer than 3 alternatives directly, request additional
    via-point routes slightly offset from the midpoint so 3 options are available.
    """
    raw_routes = _query_osrm([origin, destination])
    routes = []
    seen_signatures = set()

    def add_if_distinct(raw_route):
        formatted = _format_osrm_route(raw_route, len(routes) + 1)
        sig = (round(formatted["distance_miles"], 0), round(formatted["duration_minutes"], 0))
        if sig not in seen_signatures:
            seen_signatures.add(sig)
            routes.append(formatted)

    for r in raw_routes:
        add_if_distinct(r)
        if len(routes) == 3:
            return routes

    # Generate perpendicular midpoint offsets if OSRM returned < 3 alternatives
    mid_lat = (origin["lat"] + destination["lat"]) / 2.0
    mid_lng = (origin["lng"] + destination["lng"]) / 2.0
    dlat = destination["lat"] - origin["lat"]
    dlng = destination["lng"] - origin["lng"]

    for factor in (0.12, -0.12, 0.22, -0.22):
        if len(routes) >= 3:
            break
        via = {
            "lat": mid_lat - dlng * factor,
            "lng": mid_lng + dlat * factor,
        }
        try:
            extra = _query_osrm([origin, via, destination])
            for r in extra:
                add_if_distinct(r)
                if len(routes) >= 3:
                    break
        except (requests.RequestException, ValueError):
            continue

    return routes[:3]


def sample_checkpoints(coordinates, total_distance_miles, duration_minutes, departure_dt, interval_miles):
    """Sample checkpoints along the route polyline every `interval_miles` miles."""
    if not coordinates:
        return []
    if len(coordinates) == 1 or total_distance_miles <= 0:
        return [
            {
                "lat": coordinates[0][0],
                "lng": coordinates[0][1],
                "distance_miles": 0.0,
                "eta": departure_dt,
            }
        ]

    # Build cumulative haversine distances and scale to match OSRM total_distance_miles
    raw_cum = [0.0]
    for i in range(1, len(coordinates)):
        seg = haversine_miles(
            coordinates[i - 1][0],
            coordinates[i - 1][1],
            coordinates[i][0],
            coordinates[i][1],
        )
        raw_cum.append(raw_cum[-1] + seg)

    raw_total = raw_cum[-1] or 1.0
    scale = total_distance_miles / raw_total
    cum_miles = [d * scale for d in raw_cum]

    targets = [0.0]
    next_mile = float(interval_miles)
    while next_mile < total_distance_miles - 0.5:
        targets.append(next_mile)
        next_mile += interval_miles
    targets.append(total_distance_miles)

    checkpoints = []
    seg_idx = 0
    for target in targets:
        while seg_idx < len(cum_miles) - 2 and cum_miles[seg_idx + 1] < target:
            seg_idx += 1

        d0, d1 = cum_miles[seg_idx], cum_miles[seg_idx + 1]
        p0, p1 = coordinates[seg_idx], coordinates[seg_idx + 1]
        frac = 0.0 if d1 == d0 else (target - d0) / (d1 - d0)
        frac = max(0.0, min(1.0, frac))

        lat = p0[0] + frac * (p1[0] - p0[0])
        lng = p0[1] + frac * (p1[1] - p0[1])
        eta = departure_dt + timedelta(
            minutes=duration_minutes * (target / total_distance_miles)
        )
        checkpoints.append(
            {
                "lat": round(lat, 5),
                "lng": round(lng, 5),
                "distance_miles": round(target, 1),
                "eta": eta,
            }
        )

    return checkpoints


def fetch_weather_batch(points, forecast_days=5):
    """
    Fetch hourly weather forecasts for a list of (lat, lng) points from Open-Meteo.
    Returns a list of hourly forecast dicts aligned with `points`.
    """
    if not points:
        return []

    results = []
    batch_size = 50
    url = f"{settings.OPEN_METEO_BASE_URL}/v1/forecast"

    for i in range(0, len(points), batch_size):
        chunk = points[i : i + batch_size]
        resp = requests.get(
            url,
            params={
                "latitude": ",".join(f"{p[0]:.4f}" for p in chunk),
                "longitude": ",".join(f"{p[1]:.4f}" for p in chunk),
                "hourly": "wind_speed_10m,rain,snowfall,temperature_2m",
                "wind_speed_unit": "mph",
                "temperature_unit": "fahrenheit",
                "timezone": "UTC",
                "forecast_days": forecast_days,
            },
            headers={"User-Agent": USER_AGENT},
            timeout=REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
        payload = resp.json()

        # Open-Meteo returns a dict for 1 point and a list for >1 points.
        if isinstance(payload, list):
            results.extend(item["hourly"] for item in payload)
        else:
            results.append(payload["hourly"])

    return results


def _parse_utc_hour(iso_str):
    dt = datetime.fromisoformat(iso_str)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def extract_weather_at_time(hourly_data, target_dt):
    """Find the closest hourly forecast entry to `target_dt` (UTC)."""
    times = hourly_data.get("time", [])
    if not times:
        return {"wind_mph": 0.0, "rain_in_hr": 0.0, "snow_in_hr": 0.0, "temp_f": None}

    target_utc = target_dt.astimezone(timezone.utc)
    first_dt = _parse_utc_hour(times[0])
    hours_diff = round((target_utc - first_dt).total_seconds() / 3600.0)
    idx = max(0, min(len(times) - 1, hours_diff))

    wind_mph = float(hourly_data["wind_speed_10m"][idx] or 0.0)
    rain_mm = float(hourly_data["rain"][idx] or 0.0)
    snow_cm = float(hourly_data["snowfall"][idx] or 0.0)
    temp_f = hourly_data["temperature_2m"][idx]

    return {
        "wind_mph": round(wind_mph, 1),
        "rain_in_hr": round(rain_mm / 25.4, 2),
        "snow_in_hr": round(snow_cm / 2.54, 2),
        "temp_f": round(float(temp_f), 1) if temp_f is not None else None,
    }


def build_corridor_heatmap(routes, departure_dt, load_weight_lb):
    """
    Sample points along all route corridors and build 49 hourly frames (0-48h)
    of [lat, lng, intensity] for the frontend forecast slider.
    """
    corridor_points = []
    seen_cells = set()

    for route in routes:
        coords = route["coordinates"]
        if not coords:
            continue
        step = max(1, len(coords) // 18)
        for idx in range(0, len(coords), step):
            lat, lng = coords[idx]
            cell = (round(lat, 1), round(lng, 1))
            if cell not in seen_cells:
                seen_cells.add(cell)
                corridor_points.append((round(lat, 4), round(lng, 4)))

    if not corridor_points:
        return {"timestamps": [], "frames": []}

    forecasts = fetch_weather_batch(corridor_points, forecast_days=5)
    base_dt = departure_dt.astimezone(timezone.utc).replace(
        minute=0, second=0, microsecond=0
    )

    timestamps = []
    frames = []
    intensity_map = {1: 0.2, 2: 0.45, 3: 0.7, 4: 0.9, 5: 1.0}

    for hour_offset in range(49):
        frame_dt = base_dt + timedelta(hours=hour_offset)
        timestamps.append(frame_dt.isoformat())
        frame_points = []
        for (lat, lng), hourly in zip(corridor_points, forecasts):
            w = extract_weather_at_time(hourly, frame_dt)
            risk = evaluate_checkpoint_risk(
                w["wind_mph"], w["rain_in_hr"], w["snow_in_hr"], load_weight_lb
            )
            frame_points.append([lat, lng, intensity_map[risk["risk_score"]]])
        frames.append(frame_points)

    return {
        "timestamps": timestamps,
        "frames": frames,
    }
