from datetime import datetime
from scripts.scoring import compare_models, score_model, sunset_window


def test_sunset_window_selects_local_iso_times():
    hourly = {
        "time": ["2026-12-06T16:00", "2026-12-06T17:00", "2026-12-06T18:00", "2026-12-06T20:00"],
        "cloud_cover_low": [10, 20, 30, 40],
    }
    result = sunset_window(hourly, datetime.fromisoformat("2026-12-06T17:30"), 90, 30)
    assert len(result) == 3
    assert result[0]["cloud_cover_low"] == 10


def test_score_returns_bounded_values_and_hard_risk():
    rows = [{
        "cloud_cover_low": 15, "cloud_cover_mid": 45, "cloud_cover_high": 55,
        "precipitation_probability": 90, "precipitation": 6,
        "wind_speed_10m": 8, "wind_gusts_10m": 60,
        "visibility": 12000, "shortwave_radiation": 200,
    }]
    result = score_model(rows)
    assert 0 <= result["sunset_potential"] <= 100
    assert result["shooting_suitability"] <= 35
    assert result["hard_risk"] is True


def test_compare_models_spread():
    result = compare_models({
        "a": {"sunset_potential": 60, "shooting_suitability": 80},
        "b": {"sunset_potential": 80, "shooting_suitability": 60},
    })
    assert result["sunset_potential"]["range"] == [60, 80]
    assert result["sunset_potential"]["spread"] == 10


def test_sunset_window_accepts_timezone_aware_sunset():
    from zoneinfo import ZoneInfo
    hourly = {
        "time": ["2026-12-06T16:00", "2026-12-06T17:00", "2026-12-06T18:00"],
        "cloud_cover_low": [10, 20, 30],
    }
    sunset = datetime.fromisoformat("2026-12-06T17:30+08:00").astimezone(ZoneInfo("Asia/Shanghai"))
    result = sunset_window(hourly, sunset, 90, 30)
    assert len(result) == 3
