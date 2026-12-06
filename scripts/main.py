#!/usr/bin/env python3
"""Photography Weather Skill CLI."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

from report import render_report, write_json
from scoring import compare_models, score_model, sunset_window
from solar import solar_events
from weather_client import OpenMeteoClient, SQLiteCache

ROOT = Path(__file__).resolve().parents[1]


def load_config(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def build_report(args) -> dict:
    cfg = load_config(Path(args.config))
    defaults = cfg["defaults"]
    latitude = args.lat if args.lat is not None else defaults["latitude"]
    longitude = args.lon if args.lon is not None else defaults["longitude"]
    location = args.location or defaults["location"]
    timezone_name = args.timezone or defaults["timezone"]
    day = date.fromisoformat(args.date) if args.date else datetime.now(ZoneInfo(timezone_name)).date()

    solar = solar_events(latitude, longitude, day, timezone_name)
    cache = SQLiteCache(
        ROOT / ".cache" / "weather.sqlite3",
        ttl_seconds=int(defaults.get("cache_ttl_minutes", 30)) * 60,
    )
    client = OpenMeteoClient(
        base_url=cfg["api"]["base_url"],
        timeout=cfg["api"]["timeout_seconds"],
        cache=cache,
    )

    models = args.models.split(",") if args.models else cfg["models"]
    results = {}
    all_windows = []
    retrieved = datetime.now(ZoneInfo(timezone_name)).isoformat()

    for model in models:
        try:
            payload = client.fetch_model(
                latitude, longitude, model, timezone_name,
                args.forecast_days or defaults["forecast_days"],
            )
            window = sunset_window(
                payload["hourly"], solar["sunset"],
                int(cfg["analysis"]["sunset_window_before_minutes"]),
                int(cfg["analysis"]["sunset_window_after_minutes"]),
            )
            score = score_model(window)
            results[model] = {
                "score": score,
                "cache_hit": payload.get("_cache_hit", False),
                "retrieved_at": payload.get("_retrieved_at", retrieved),
                "timezone": payload.get("timezone"),
                "hourly_window": window,
            }
            if not all_windows and window:
                all_windows = window
        except Exception as exc:
            results[model] = {"error": str(exc)}

    valid_scores = {
        name: item["score"] for name, item in results.items()
        if "score" in item and item["score"].get("sunset_potential") is not None
    }
    solar_out = {
        key: value.isoformat() if isinstance(value, datetime) else value
        for key, value in solar.items() if key != "observer"
    }
    report = {
        "location": location, "latitude": latitude, "longitude": longitude,
        "timezone": timezone_name, "date": day.isoformat(),
        "retrieved_at": retrieved, "solar": solar_out,
        "models": results, "comparison": compare_models(valid_scores),
        "hourly_window": all_windows,
    }
    return report


def parse_args():
    parser = argparse.ArgumentParser(description="Photography weather forecast and sunset analysis")
    parser.add_argument("--date", help="Local date YYYY-MM-DD; defaults to today")
    parser.add_argument("--location", help="Display name; defaults to Shenzhen")
    parser.add_argument("--lat", type=float, help="Latitude")
    parser.add_argument("--lon", type=float, help="Longitude")
    parser.add_argument("--timezone", help="IANA timezone; defaults to Asia/Shanghai")
    parser.add_argument("--models", help="Comma-separated Open-Meteo model IDs")
    parser.add_argument("--forecast-days", type=int, help="Forecast horizon (API/model dependent)")
    parser.add_argument("--config", default=str(ROOT / "config" / "settings.yaml"))
    parser.add_argument("--json", dest="json_path", help="Also write full JSON report to this path")
    parser.add_argument("--quiet", action="store_true", help="Only output JSON")
    return parser.parse_args()


def main():
    args = parse_args()
    try:
        report = build_report(args)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if args.json_path:
        write_json(report, args.json_path)
    if args.quiet:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(render_report(report))
    if not any("score" in item for item in report["models"].values()):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
