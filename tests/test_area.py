from datetime import date, datetime, timedelta
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest

from scripts import main
from scripts.area import daylight_score, destination, sample_points, solar_score
from scripts.solar import solar_events, sun_position
from scripts.weather_client import OpenMeteoClient


def test_solar_and_directional_sampling():
    sunset = sample_points(22.53, 113.88, "sunset", 246)
    assert len(sunset) == 31
    assert {point["bearing"] for point in sunset[1:]} == {241, 246, 251}
    assert max(point["distance_km"] for point in sunset) == 300
    assert len(sample_points(22.53, 113.88, "soft-light", None)) == 25
    assert len(sample_points(22.53, 113.88, "clear-view", 246)) == 10
    assert destination(0, 179.9, 90, 100)[1] < -179


def fixed_sample(event, distance, low, bearing, grid=None):
    hourly = {}
    hour = event.replace(minute=0, second=0, microsecond=0)
    for offset in (-1, 0, 1, 2):
        stamp = (hour + timedelta(hours=offset)).strftime("%Y-%m-%dT%H:%M")
        hourly[stamp] = {"cloud_cover_low": low, "cloud_cover_mid": 40, "cloud_cover_high": 55}
    return {"point": {"distance_km": distance, "bearing": bearing}, "grid": grid or (distance, 0),
            "hourly": hourly}


@pytest.mark.parametrize("scene", ["sunrise", "sunset"])
def test_solar_score_penalizes_clouds_that_can_reach_view(scene):
    coords = 22.534803, 113.887139
    event = solar_events(*coords, date(2026, 12, 5), "Asia/Shanghai")[scene]
    bearing = sun_position(*coords, event)['azimuth']
    background = [fixed_sample(event, 15, 0, bearing), fixed_sample(event, 60, 0, bearing)]
    assert solar_score([fixed_sample(event, 15, 0, bearing), fixed_sample(event, 60, 0, bearing, (15, 0))],
                       scene, event, coords)[0] is None
    clear, clear_details = solar_score(background + [fixed_sample(event, 100, 0, bearing)], scene, event, coords)
    obstructed, details = solar_score(background + [fixed_sample(event, 100, 95, bearing)], scene, event, coords)
    distant, _ = solar_score(background + [fixed_sample(event, 300, 95, bearing)], scene, event, coords)
    assert obstructed < distant == clear
    assert details["disk_visibility"] < clear_details["disk_visibility"]
    assert details["strongest_distance_km"] == 100


def test_daylight_scenes_rank_different_hours():
    start = datetime(2026, 12, 5, 11)
    stop = start + timedelta(hours=1)
    samples = [{"grid": (lat, 0), "hourly": {
        start.isoformat(timespec="minutes"): {"cloud_cover": 85, "visibility": 5000, "cloud_cover_low": 70},
        stop.isoformat(timespec="minutes"): {"cloud_cover": 10, "visibility": 30000, "cloud_cover_low": 5},
    }} for lat in (1, 2)]
    assert daylight_score(samples, "soft-light", start)[0] > daylight_score(samples, "soft-light", stop)[0]
    assert daylight_score(samples, "clear-view", stop)[0] > daylight_score(samples, "clear-view", start)[0]
    assert daylight_score(samples[:1], "clear-view", stop)[0] is None


def test_interval_risk_and_model_range():
    start = datetime(2026, 12, 5, 10)
    stop = start + timedelta(hours=1)
    entries = {"a": {"total": 70, "hard_risk": False}}
    assert main.aggregate_window(start, stop, entries, None)["confidence"] == "low"
    entries["b"] = {"total": 90, "hard_risk": False}
    result = main.aggregate_window(start, stop, entries, None)
    assert result["total"] == 80 and result["range"] == [70, 90]
    assert main.aggregate_window(start, stop, entries, "台风警报")["status"] == "unsafe"
    assert main.aggregate_window(start, stop, {}, None)["status"] == "insufficient_data"
    entries["b"]["hard_risk"] = True
    assert main.aggregate_window(start, stop, entries, None)["status"] == "unsafe"
    index = {"2026-12-05T10:00": {"precipitation": 0, "wind_gusts_10m": 8},
             "2026-12-05T11:00": {"precipitation": 6, "wind_gusts_10m": 58}}
    assert main.interval_rows(index, start, stop)[0]["precipitation"] == 6


def test_historical_cli_scores_area_and_preserves_local_report(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "ROOT", tmp_path)
    config = tmp_path / "config.yaml"
    config.write_text("""
defaults:
  latitude: 22.53
  longitude: 113.88
  location: qianhai
  timezone: Asia/Shanghai
  forecast_days: 7
models: [test]
analysis:
  sunset_window_before_minutes: 90
  sunset_window_after_minutes: 30
api:
  base_url: https://example.org/forecast
  historical_url: https://example.org/history
  timeout_seconds: 5
""")

    def fetch(client, points, model, tz, first_day, last_day):
        assert client.base_url.endswith("/history")
        assert len(points) == 31
        assert first_day == last_day == date(2026, 12, 5)
        hours = {"time": ["2026-12-05T16:00", "2026-12-05T17:00", "2026-12-05T18:00",
                          "2026-12-05T19:00"], "cloud_cover_low": [5] * 4,
                 "cloud_cover_mid": [40] * 4, "cloud_cover_high": [55] * 4,
                 "precipitation": [0] * 4, "wind_gusts_10m": [15] * 4}
        return {"_cache_hit": False, "_retrieved_at": "2026-12-06T04:00:00+00:00",
                "locations": [{"latitude": p["latitude"], "longitude": p["longitude"],
                               "hourly": hours} for p in points]}

    monkeypatch.setattr(OpenMeteoClient, "fetch_area", fetch)
    args = SimpleNamespace(config=str(config), date="2026-12-05", lat=None, lon=None, location=None,
                           timezone=None, models=None, start=None, end=None, scene="sunset",
                           forecast_days=None, azimuth=None, warning=None)
    report = main.build_report(args)
    assert report["historical"] and report["solar_event_elapsed"]
    assert report["models"]["test"]["unique_area_grids"] == 30
    assert report["hourly_window"]
    assert report["recommendations"][0]["confidence"] == "low"
    assert report["recommendations"][0]["total"] > 80


def test_windows_use_future_daylight_and_allow_a_time_range():
    tz = ZoneInfo("Asia/Shanghai")
    now = datetime(2026, 12, 6, 12, 3, tzinfo=tz)
    solar = solar_events(22.53, 113.88, now.date(), tz)
    solar["coordinates"] = (22.53, 113.88)
    start = now.replace(hour=11, minute=0)
    end = now.replace(hour=15, minute=0)
    windows = main.candidate_windows("clear-view", solar, now, start, end)
    assert [item[0].hour for item in windows] == [13, 14]
