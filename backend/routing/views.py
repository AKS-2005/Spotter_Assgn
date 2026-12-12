from datetime import timezone

import requests
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .risk import evaluate_checkpoint_risk, rank_routes, summarize_route_risk
from .serializers import RouteAnalyzeRequestSerializer
from .services import (
    build_corridor_heatmap,
    extract_weather_at_time,
    fetch_route_alternatives,
    fetch_weather_batch,
    geocode_location,
    sample_checkpoints,
)


class HealthView(APIView):
    def get(self, request):
        return Response({"status": "ok"})


class AnalyzeRoutesView(APIView):
    def post(self, request):
        serializer = RouteAnalyzeRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"error": "Invalid request parameters", "details": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        data = serializer.validated_data
        departure_dt = data["departure_time"]
        if departure_dt.tzinfo is None:
            departure_dt = departure_dt.replace(tzinfo=timezone.utc)
        else:
            departure_dt = departure_dt.astimezone(timezone.utc)

        load_weight = data["load_weight"]
        interval_miles = int(data["interval_miles"])

        try:
            origin = geocode_location(data["origin"])
            destination = geocode_location(data["destination"])
            routes = fetch_route_alternatives(origin, destination)

            all_checkpoints = []
            route_checkpoint_ranges = []
            for route in routes:
                cps = sample_checkpoints(
                    route["coordinates"],
                    route["distance_miles"],
                    route["duration_minutes"],
                    departure_dt,
                    interval_miles,
                )
                start_idx = len(all_checkpoints)
                all_checkpoints.extend(cps)
                route_checkpoint_ranges.append((start_idx, len(all_checkpoints)))

            points = [(cp["lat"], cp["lng"]) for cp in all_checkpoints]
            weather_forecasts = fetch_weather_batch(points, forecast_days=5)

            for route, (start_idx, end_idx) in zip(routes, route_checkpoint_ranges):
                evaluated_cps = []
                for idx in range(start_idx, end_idx):
                    cp = all_checkpoints[idx]
                    weather = extract_weather_at_time(weather_forecasts[idx], cp["eta"])
                    risk = evaluate_checkpoint_risk(
                        weather["wind_mph"],
                        weather["rain_in_hr"],
                        weather["snow_in_hr"],
                        load_weight,
                    )
                    evaluated_cps.append(
                        {
                            "lat": cp["lat"],
                            "lng": cp["lng"],
                            "distance_miles": cp["distance_miles"],
                            "eta": cp["eta"].isoformat(),
                            "weather": weather,
                            "risk_level": risk["risk_level"],
                            "risk_score": risk["risk_score"],
                            "wind_risk": risk["wind_risk"],
                            "rain_risk": risk["rain_risk"],
                            "snow_risk": risk["snow_risk"],
                            "reasons": risk["reasons"],
                        }
                    )

                route["checkpoints"] = evaluated_cps
                route["summary"] = summarize_route_risk(
                    evaluated_cps, route["distance_miles"], route["duration_minutes"]
                )

            rank_routes(routes)
            heatmap = build_corridor_heatmap(routes, departure_dt, load_weight)

            return Response(
                {
                    "origin": origin,
                    "destination": destination,
                    "departure_time": departure_dt.isoformat(),
                    "load_weight": load_weight,
                    "interval_miles": interval_miles,
                    "routes": routes,
                    "heatmap": heatmap,
                }
            )
        except ValueError as exc:
            return Response(
                {"error": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except requests.RequestException as exc:
            return Response(
                {"error": f"External routing or weather service error: {exc}"},
                status=status.HTTP_502_BAD_GATEWAY,
            )
