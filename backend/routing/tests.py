from datetime import datetime, timedelta, timezone

from django.test import SimpleTestCase

from .risk import (
    classify_rain,
    classify_snow,
    classify_wind,
    evaluate_checkpoint_risk,
    rank_routes,
    summarize_route_risk,
)
from .services import sample_checkpoints


class RiskClassificationTests(SimpleTestCase):
    def test_wind_thresholds_and_load_rules(self):
        self.assertEqual(classify_wind(24.9, 10000), "Low")
        self.assertEqual(classify_wind(25.0, 10000), "Moderate")
        self.assertEqual(classify_wind(34.9, 10000), "Moderate")

        # 35-44 mph: High normally, Severe when load > 40,000 lb
        self.assertEqual(classify_wind(35.0, 40000), "High")
        self.assertEqual(classify_wind(40.0, 40001), "Severe")

        # 45-54 mph: Severe normally, No Travel when load > 30,000 lb
        self.assertEqual(classify_wind(45.0, 30000), "Severe")
        self.assertEqual(classify_wind(48.0, 30001), "No Travel")

        # >= 55 mph: No Travel for any load
        self.assertEqual(classify_wind(55.0, 0), "No Travel")
        self.assertEqual(classify_wind(65.0, 45000), "No Travel")

    def test_rain_thresholds(self):
        self.assertEqual(classify_rain(0.05), "Low")
        self.assertEqual(classify_rain(0.10), "Moderate")
        self.assertEqual(classify_rain(0.25), "High")
        self.assertEqual(classify_rain(0.50), "Severe")
        self.assertEqual(classify_rain(1.00), "Severe")
        self.assertEqual(classify_rain(1.01), "No Travel")

    def test_snow_thresholds(self):
        self.assertEqual(classify_snow(0.4), "Low")
        self.assertEqual(classify_snow(0.5), "Moderate")
        self.assertEqual(classify_snow(1.0), "High")
        self.assertEqual(classify_snow(2.0), "Severe")
        self.assertEqual(classify_snow(3.0), "Severe")
        self.assertEqual(classify_snow(3.1), "No Travel")

    def test_combined_checkpoint_risk_picks_highest(self):
        result = evaluate_checkpoint_risk(
            wind_mph=20.0, rain_in_hr=0.60, snow_in_hr=0.0, load_weight_lb=25000
        )
        self.assertEqual(result["risk_level"], "Severe")
        self.assertEqual(result["rain_risk"], "Severe")
        self.assertEqual(result["wind_risk"], "Low")


class RouteRankingTests(SimpleTestCase):
    def test_route_ranking_priority(self):
        # Route A: 20 severe miles, 100 min
        # Route B: 0 severe miles, 30 high miles, 120 min
        # Route C: 0 severe miles, 10 high miles, 140 min
        routes = [
            {
                "id": "A",
                "summary": {
                    "no_travel_miles": 0.0,
                    "severe_miles": 20.0,
                    "high_miles": 0.0,
                    "avg_risk": 1.8,
                    "duration_minutes": 100.0,
                },
            },
            {
                "id": "B",
                "summary": {
                    "no_travel_miles": 0.0,
                    "severe_miles": 0.0,
                    "high_miles": 30.0,
                    "avg_risk": 1.5,
                    "duration_minutes": 120.0,
                },
            },
            {
                "id": "C",
                "summary": {
                    "no_travel_miles": 0.0,
                    "severe_miles": 0.0,
                    "high_miles": 10.0,
                    "avg_risk": 1.6,
                    "duration_minutes": 140.0,
                },
            },
        ]
        ranked = rank_routes(routes)
        self.assertEqual([r["id"] for r in ranked], ["C", "B", "A"])
        self.assertTrue(ranked[0]["is_recommended"])
        self.assertFalse(ranked[1]["is_recommended"])

    def test_summarize_route_risk_segment_miles(self):
        checkpoints = [
            {"distance_miles": 0.0, "risk_level": "Low", "risk_score": 1},
            {"distance_miles": 25.0, "risk_level": "High", "risk_score": 3},
            {"distance_miles": 50.0, "risk_level": "Severe", "risk_score": 4},
        ]
        summary = summarize_route_risk(checkpoints, total_distance_miles=50.0, duration_minutes=50.0)
        self.assertEqual(summary["low_miles"], 12.5)
        self.assertEqual(summary["high_miles"], 25.0)
        self.assertEqual(summary["severe_miles"], 12.5)


class CheckpointSamplingTests(SimpleTestCase):
    def test_sample_checkpoints_intervals_and_eta(self):
        coords = [[41.8, -87.6], [42.5, -87.6]]
        departure = datetime(2026, 12, 12, 12, 0, tzinfo=timezone.utc)
        cps = sample_checkpoints(
            coords,
            total_distance_miles=50.0,
            duration_minutes=60.0,
            departure_dt=departure,
            interval_miles=25,
        )
        self.assertEqual([c["distance_miles"] for c in cps], [0.0, 25.0, 50.0])
        self.assertEqual(cps[0]["eta"], departure)
        self.assertEqual(cps[1]["eta"], departure + timedelta(minutes=30))
        self.assertEqual(cps[2]["eta"], departure + timedelta(minutes=60))
