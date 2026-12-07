#!/usr/bin/env python3
"""Photography weather CLI."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, time, timedelta
from pathlib import Path
from statistics import median
from zoneinfo import ZoneInfo

import yaml

if __package__:
    from .area import (CLOUD_FIELDS, SCENES, SOLAR_SCENES, candidate_windows, daylight_score,
                      hourly_row, row_index, sample_points, solar_score)
    from .report import render_report, write_json
    from .scoring import compare_models, score_model, sunset_window
    from .solar import solar_events, sun_position
    from .weather_client import OpenMeteoClient, SQLiteCache, WeatherFetchError
else:
    from area import (CLOUD_FIELDS, SCENES, SOLAR_SCENES, candidate_windows, daylight_score,
                      hourly_row, row_index, sample_points, solar_score)
    from report import render_report, write_json
    from scoring import compare_models, score_model, sunset_window
    from solar import solar_events, sun_position
    from weather_client import OpenMeteoClient, SQLiteCache, WeatherFetchError

ROOT = Path(__file__).resolve().parents[1]


def load_config(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def interval_rows(index, start, stop):
    first = start.replace(minute=0, second=0, microsecond=0)
    hours = []
    while first < stop:
        row = hourly_row(index, first)
        ending = hourly_row(index, first + timedelta(hours=1))
        if row:
            hours.append({**row, "precipitation": ending.get("precipitation"),
                          "wind_gusts_10m": ending.get("wind_gusts_10m"),
                          "weather_code": max(row.get("weather_code") or 0,
                                              ending.get("weather_code") or 0)})
        first += timedelta(hours=1)
    return hours


def score_window(scene, start, stop, solar, local_index, samples):
    rows = interval_rows(local_index, start, stop)
    local = score_model(rows)
    hard_risk = any((row.get("precipitation") or 0) >= 5
                    or (row.get("wind_gusts_10m") or 0) >= 55
                    or (row.get("weather_code") or 0) >= 95 for row in rows)
    usable_site = bool(rows) and all(
        any(row.get(field) is not None for row in rows)
        for field in ("precipitation", "wind_gusts_10m"))
    local_score = local["shooting_suitability"] if usable_site else None
    if scene in SOLAR_SCENES:
        condition, details = solar_score(samples, scene, solar[scene], solar["coordinates"])
    else:
        condition, details = daylight_score(samples, scene, start)
    total = None
    if condition is not None and local_score is not None:
        total = round(0.60 * condition + 0.40 * local_score)
    return {"total": total, "scene_score": condition, "site_score": local_score,
            "hard_risk": hard_risk, "site_averages": local.get("averages", {}), **details}


def aggregate_window(start, stop, model_scores, warning):
    values = [item["total"] for item in model_scores.values() if item["total"] is not None]
    risk = any(item["hard_risk"] for item in model_scores.values())
    total = round(median(values)) if values else None
    spread = [min(values), max(values)] if values else None
    if warning or risk:
        status = "unsafe"
    elif not values:
        status = "insufficient_data"
    else:
        status = "scored"
    confidence = ("insufficient" if not values else
                  "low" if len(values) == 1 or spread[1] - spread[0] >= 20 else "normal")
    return {"start": start.isoformat(), "end": stop.isoformat(), "total": total,
            "range": spread, "confidence": confidence, "status": status,
            "models": model_scores, "model_count": len(values)}


def window_kwargs(args, day, tz):
    if (args.start is None) != (args.end is None):
        raise ValueError("--start and --end must be supplied together")
    if args.start is None:
        return None, None
    raw = (args.start, args.end)
    if any(len(value) != 5 or value[2] != ":" for value in raw):
        raise ValueError("--start and --end use local HH:MM")
    values = [time.fromisoformat(value) for value in raw]
    if any(value.tzinfo or value.second or value.microsecond for value in values):
        raise ValueError("--start and --end use local HH:MM")
    if values[0] >= values[1]:
        raise ValueError("--end must be later on the same local date")
    return tuple(datetime.combine(day, value, tz) for value in values)


def build_report(args):
    cfg = load_config(Path(args.config))
    defaults = cfg["defaults"]
    lat = args.lat if args.lat is not None else defaults["latitude"]
    lon = args.lon if args.lon is not None else defaults["longitude"]
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("coordinates must be within ±90° latitude and ±180° longitude")
    tz = ZoneInfo(args.timezone or defaults["timezone"])
    now = datetime.now(tz)
    day = date.fromisoformat(args.date) if args.date else now.date()
    first, last = window_kwargs(args, day, tz)
    forecast_days = args.forecast_days if args.forecast_days is not None else defaults["forecast_days"]
    if forecast_days < 1 or (day - now.date()).days >= forecast_days:
        raise ValueError("requested date is outside the forecast horizon")
    if args.azimuth is not None and (args.scene != "clear-view" or not 0 <= args.azimuth < 360):
        raise ValueError("--azimuth accepts [0, 360) in clear-view mode")

    solar = solar_events(lat, lon, day, tz)
    solar.update(coordinates=(lat, lon), day_start=datetime.combine(day, time(), tz),
                 day_end=datetime.combine(day + timedelta(days=1), time(), tz))
    event = solar.get(args.scene) if args.scene in SOLAR_SCENES else None
    bearing = sun_position(lat, lon, event)["azimuth"] if event else args.azimuth
    windows = candidate_windows(args.scene, solar, now, first, last)
    points = sample_points(lat, lon, args.scene, bearing) if windows else []
    cache = SQLiteCache(ROOT / ".cache" / "weather.sqlite3",
                        ttl_seconds=int(defaults.get("cache_ttl_minutes", 30)) * 60)
    api = cfg["api"]
    historical = day < now.date()
    client = OpenMeteoClient(
        base_url=(api.get("historical_url", "https://historical-forecast-api.open-meteo.com/v1/forecast")
                  if historical else api["base_url"]),
        timeout=api["timeout_seconds"], cache=cache,
    )
    models = (args.models or ",".join(cfg["models"])).split(",")
    results, by_window = {}, [{} for _ in windows]
    site_window = []
    for model in dict.fromkeys(name.strip() for name in models if name.strip()):
        if not windows:
            break
        try:
            first_day = min(day, windows[0][0].date())
            last_day = max(day, (windows[-1][1] + timedelta(minutes=59)).date())
            response = client.fetch_area(points, model, tz.key, first_day, last_day)
        except WeatherFetchError as exc:
            results[model] = {"error": str(exc)}
            continue
        records = []
        for point, payload in zip(points, response["locations"]):
            grid = payload.get("latitude"), payload.get("longitude")
            hourly = row_index(payload.get("hourly", {}))
            records.append({"point": point, "grid": grid, "hourly": hourly})
        site = records[0]
        area = [sample for sample in records[1:]
                if sample["grid"] != site["grid"] and None not in sample["grid"] and sample["hourly"]]
        included = set()
        for start, stop in windows:
            left = start.replace(minute=0, second=0, microsecond=0)
            right = stop.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
            while left <= right:
                included.add(left.strftime("%Y-%m-%dT%H:%M"))
                left += timedelta(hours=1)
        weather = [{**row, "time": stamp} for stamp, row in sorted(site["hourly"].items())
                   if stamp in included]
        legacy_event = solar["sunset"] if args.scene == "sunset" else event
        if legacy_event:
            window = sunset_window(response["locations"][0].get("hourly", {}), legacy_event,
                                   cfg["analysis"]["sunset_window_before_minutes"],
                                   cfg["analysis"]["sunset_window_after_minutes"])
        else:
            window = weather
        if not site_window and window:
            site_window = window
        for results_at_time, (start, stop) in zip(by_window, windows):
            results_at_time[model] = score_window(args.scene, start, stop, solar, site["hourly"], area)
        fields = (*CLOUD_FIELDS, "visibility")
        results[model] = {
            "score": score_model(window), "hourly_window": window,
            "timezone": tz.key, "cache_hit": response["_cache_hit"],
            "retrieved_at": response["_retrieved_at"],
            "unique_area_grids": len({sample["grid"] for sample in area}),
            "missing_area_fields": [field for field in fields if not any(
                row.get(field) is not None for sample in area
                for stamp, row in sample["hourly"].items() if stamp in included)],
            "area_samples": [{"point": sample["point"], "grid": sample["grid"],
                              "hourly": {stamp: {key: row.get(key) for key in fields}
                                         for stamp, row in sample["hourly"].items() if stamp in included}}
                             for sample in records[1:]],
        }
    assessments = [aggregate_window(start, stop, scores, args.warning)
                   for (start, stop), scores in zip(windows, by_window)]
    ranked = sorted((item for item in assessments if item["status"] == "scored"),
                    key=lambda item: (-item["total"], item["start"]))
    status = ("unsafe" if args.warning or (assessments and all(
        item["status"] == "unsafe" for item in assessments)) else
        "scored" if ranked else "insufficient_data" if windows else "no_window")
    solar_out = {key: value.isoformat() if isinstance(value, datetime) else value
                 for key, value in solar.items()
                 if key not in {"observer", "coordinates", "day_start", "day_end"}}
    valid_scores = {model: item["score"] for model, item in results.items()
                    if item.get("score", {}).get("sunset_potential") is not None}
    return {
        "location": args.location or defaults["location"], "latitude": lat, "longitude": lon,
        "timezone": tz.key, "date": day.isoformat(), "retrieved_at": now.isoformat(),
        "scene": args.scene, "solar": solar_out, "bearing": bearing,
        "solar_event_elapsed": bool(event and event < now),
        "source": client.base_url, "historical": historical, "sampling": points,
        "models": results, "comparison": compare_models(valid_scores), "hourly_window": site_window,
        "candidates": assessments, "recommendations": ranked[:2], "status": status,
        "official_warning": args.warning,
    }


def parse_args():
    parser = argparse.ArgumentParser(description="Weather and area scores for landscape photography")
    parser.add_argument("--date", help="Local date YYYY-MM-DD; defaults to today")
    parser.add_argument("--location", help="Display name; defaults to Shenzhen")
    parser.add_argument("--lat", type=float, help="Latitude")
    parser.add_argument("--lon", type=float, help="Longitude")
    parser.add_argument("--timezone", help="IANA timezone; defaults to Asia/Shanghai")
    parser.add_argument("--models", help="Comma-separated Open-Meteo model IDs")
    parser.add_argument("--forecast-days", type=int, help="Maximum forecast horizon in days")
    parser.add_argument("--scene", choices=SCENES, default="sunset")
    parser.add_argument("--start", help="Start of local time window, HH:MM")
    parser.add_argument("--end", help="End of local time window, HH:MM")
    parser.add_argument("--azimuth", type=float, help="Optional true-north bearing for clear-view")
    parser.add_argument("--warning", help="Locally verified official dangerous-weather warning")
    parser.add_argument("--config", default=str(ROOT / "config" / "settings.yaml"))
    parser.add_argument("--json", dest="json_path", help="Also write full JSON report to this path")
    parser.add_argument("--quiet", action="store_true", help="Only output JSON")
    return parser.parse_args()


def main():
    args = parse_args()
    try:
        report = build_report(args)
    except (ValueError, KeyError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    if args.json_path:
        write_json(report, args.json_path)
    if args.quiet:
        print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
    else:
        print(render_report(report))
    if report["status"] == "insufficient_data" and not any(
        item.get("hourly_window") for item in report["models"].values()
    ):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
