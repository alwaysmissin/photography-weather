"""Transparent v0.1 heuristic scores; not a meteorological nowcast."""
from __future__ import annotations

from datetime import datetime, timedelta
from statistics import mean, pstdev


def _clamp(value: float, low: float = 0, high: float = 100) -> float:
    return max(low, min(high, value))


def _number(row: dict, key: str):
    value = row.get(key)
    return float(value) if value is not None else None


def sunset_window(hourly: dict, sunset: datetime, before_minutes=90, after_minutes=30):
    times = hourly.get("time", [])
    # Open-Meteo returns local wall-clock timestamps without a UTC offset,
    # while Astral returns timezone-aware datetimes. Compare in local wall time.
    if sunset.tzinfo is not None:
        sunset = sunset.replace(tzinfo=None)
    start = sunset - timedelta(minutes=before_minutes)
    end = sunset + timedelta(minutes=after_minutes)
    selected = []
    for i, stamp in enumerate(times):
        try:
            dt = datetime.fromisoformat(stamp)
        except (TypeError, ValueError):
            continue
        if start <= dt <= end:
            row = {"time": stamp}
            for key, values in hourly.items():
                if key == "time":
                    continue
                row[key] = values[i] if i < len(values) else None
            selected.append(row)
    return selected


def score_model(rows: list[dict]) -> dict:
    if not rows:
        return {"sunset_potential": None, "shooting_suitability": None,
                "reason": "No hourly data in sunset window"}

    def avg(key):
        vals = [_number(r, key) for r in rows]
        vals = [v for v in vals if v is not None]
        return mean(vals) if vals else None

    low, mid, high = avg("cloud_cover_low"), avg("cloud_cover_mid"), avg("cloud_cover_high")
    rain_prob, rain_mm = avg("precipitation_probability"), avg("precipitation")
    wind, gust, vis = avg("wind_speed_10m"), avg("wind_gusts_10m"), avg("visibility")
    ghi = avg("shortwave_radiation")

    # Reward some mid/high cloud while penalising heavy low cloud. This is an
    # intentionally simple heuristic and cannot see cloud optical thickness
    # or whether the western horizon is blocked.
    cloud_component = 50.0
    if mid is not None:
        cloud_component += 0.30 * (35 - abs(mid - 40))
    if high is not None:
        cloud_component += 0.25 * (35 - abs(high - 45))
    if low is not None:
        cloud_component -= max(0, low - 25) * 0.55
    if ghi is not None:
        cloud_component += min(10, max(-10, (ghi - 100) / 35))
    sunset_score = _clamp(cloud_component)

    rain_penalty = 0 if rain_prob is None else max(0, rain_prob - 10) * 0.75
    if rain_mm is not None:
        rain_penalty += min(35, rain_mm * 12)
    wind_penalty = 0 if wind is None else max(0, wind - 10) * 1.1
    gust_penalty = 0 if gust is None else max(0, gust - 20) * 0.8
    visibility_score = 70 if vis is None else _clamp((vis / 1000 - 2) * 8, 0, 100)

    suitability = (
        100 - rain_penalty
        - wind_penalty - gust_penalty
    ) * 0.75 + visibility_score * 0.25
    suitability = _clamp(suitability)

    hard_risk = (
        (rain_prob is not None and rain_prob >= 80)
        or (rain_mm is not None and rain_mm >= 5)
        or (gust is not None and gust >= 55)
    )
    if hard_risk:
        suitability = min(suitability, 35)

    return {
        "sunset_potential": round(sunset_score),
        "shooting_suitability": round(suitability),
        "hard_risk": hard_risk,
        "averages": {
            "cloud_low_pct": _round(low), "cloud_mid_pct": _round(mid),
            "cloud_high_pct": _round(high), "precip_probability_pct": _round(rain_prob),
            "precipitation_mm": _round(rain_mm), "wind_kmh": _round(wind),
            "gust_kmh": _round(gust),
            "visibility_km": _round(None if vis is None else vis / 1000),
            "shortwave_wm2": _round(ghi),
        },
    }


def _round(value):
    return None if value is None else round(value, 1)


def compare_models(scores: dict[str, dict]) -> dict:
    result = {}
    for key in ("sunset_potential", "shooting_suitability"):
        values = [v[key] for v in scores.values() if v.get(key) is not None]
        result[key] = {
            "mean": round(mean(values), 1) if values else None,
            "range": [min(values), max(values)] if values else None,
            "spread": round(pstdev(values), 1) if len(values) > 1 else 0 if values else None,
            "models_available": len(values),
        }
    return result
