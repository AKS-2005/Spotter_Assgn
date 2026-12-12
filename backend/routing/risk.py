RISK_SCORES = {
    "Low": 1,
    "Moderate": 2,
    "High": 3,
    "Severe": 4,
    "No Travel": 5,
}


def classify_wind(wind_mph, load_weight_lb):
    """Classify wind risk using the assignment thresholds and load weight rules."""
    if wind_mph >= 55:
        return "No Travel"
    if wind_mph >= 45:
        return "No Travel" if load_weight_lb > 30000 else "Severe"
    if wind_mph >= 35:
        return "Severe" if load_weight_lb > 40000 else "High"
    if wind_mph >= 25:
        return "Moderate"
    return "Low"


def classify_rain(rain_in_hr):
    """Classify rainfall rate (inches/hour) using assignment thresholds."""
    if rain_in_hr > 1.00:
        return "No Travel"
    if rain_in_hr >= 0.50:
        return "Severe"
    if rain_in_hr >= 0.25:
        return "High"
    if rain_in_hr >= 0.10:
        return "Moderate"
    return "Low"


def classify_snow(snow_in_hr):
    """Classify snowfall rate (inches/hour) using assignment thresholds."""
    if snow_in_hr > 3.0:
        return "No Travel"
    if snow_in_hr >= 2.0:
        return "Severe"
    if snow_in_hr >= 1.0:
        return "High"
    if snow_in_hr >= 0.5:
        return "Moderate"
    return "Low"


def evaluate_checkpoint_risk(wind_mph, rain_in_hr, snow_in_hr, load_weight_lb):
    """Return combined risk level, numeric score, and per-condition breakdown."""
    wind_risk = classify_wind(wind_mph, load_weight_lb)
    rain_risk = classify_rain(rain_in_hr)
    snow_risk = classify_snow(snow_in_hr)

    overall_level = max(
        [wind_risk, rain_risk, snow_risk],
        key=lambda level: RISK_SCORES[level],
    )

    reasons = []
    if wind_risk != "Low":
        reasons.append(f"Wind {wind_mph:.1f} mph ({wind_risk})")
    if rain_risk != "Low":
        reasons.append(f"Rain {rain_in_hr:.2f} in/hr ({rain_risk})")
    if snow_risk != "Low":
        reasons.append(f"Snow {snow_in_hr:.2f} in/hr ({snow_risk})")

    return {
        "risk_level": overall_level,
        "risk_score": RISK_SCORES[overall_level],
        "wind_risk": wind_risk,
        "rain_risk": rain_risk,
        "snow_risk": snow_risk,
        "reasons": reasons,
    }


def summarize_route_risk(checkpoints, total_distance_miles, duration_minutes):
    """Aggregate checkpoint risks into route-level metrics."""
    if not checkpoints:
        return {
            "severe_miles": 0.0,
            "high_miles": 0.0,
            "no_travel_miles": 0.0,
            "moderate_miles": 0.0,
            "low_miles": round(total_distance_miles, 1),
            "avg_risk": 1.0,
            "max_risk_level": "Low",
            "has_no_travel": False,
            "duration_minutes": round(duration_minutes, 1),
        }

    # Assign each checkpoint the half-interval distance around it so segment miles sum to total_distance_miles.
    distances = [cp["distance_miles"] for cp in checkpoints]
    segment_miles_list = []
    for i, d in enumerate(distances):
        left = 0.0 if i == 0 else (distances[i - 1] + d) / 2.0
        right = (
            total_distance_miles
            if i == len(distances) - 1
            else (d + distances[i + 1]) / 2.0
        )
        segment_miles_list.append(max(0.0, right - left))

    counts = {"Low": 0.0, "Moderate": 0.0, "High": 0.0, "Severe": 0.0, "No Travel": 0.0}
    weighted_score_sum = 0.0
    max_risk_level = "Low"

    for cp, seg_miles in zip(checkpoints, segment_miles_list):
        level = cp["risk_level"]
        counts[level] += seg_miles
        weighted_score_sum += cp["risk_score"] * seg_miles
        if RISK_SCORES[level] > RISK_SCORES[max_risk_level]:
            max_risk_level = level

    denom = sum(segment_miles_list) or 1.0
    avg_risk = weighted_score_sum / denom

    return {
        "severe_miles": round(counts["Severe"], 1),
        "high_miles": round(counts["High"], 1),
        "no_travel_miles": round(counts["No Travel"], 1),
        "moderate_miles": round(counts["Moderate"], 1),
        "low_miles": round(counts["Low"], 1),
        "avg_risk": round(avg_risk, 2),
        "max_risk_level": max_risk_level,
        "has_no_travel": counts["No Travel"] > 0,
        "duration_minutes": round(duration_minutes, 1),
    }


def rank_routes(routes):
    """
    Sort routes in place by recommendation priority:
    1. Fewest No Travel miles (safety gate)
    2. Fewest Severe miles
    3. Fewest High miles
    4. Lowest average risk
    5. Shortest travel time
    """
    routes.sort(
        key=lambda r: (
            r["summary"]["no_travel_miles"],
            r["summary"]["severe_miles"],
            r["summary"]["high_miles"],
            r["summary"]["avg_risk"],
            r["summary"]["duration_minutes"],
        )
    )
    for idx, route in enumerate(routes):
        route["rank"] = idx + 1
        route["is_recommended"] = idx == 0
    return routes
