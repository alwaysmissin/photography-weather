from datetime import date
from scripts.solar import solar_events, sun_position


def test_solar_events_are_timezone_aware():
    result = solar_events(22.5431, 114.0579, date(2026, 12, 6), "Asia/Shanghai")
    assert result["sunrise"].tzinfo is not None
    assert result["sunset"].tzinfo is not None
    assert 0 <= result["sunset_azimuth"] <= 360


def test_sun_position():
    from datetime import datetime
    from zoneinfo import ZoneInfo
    result = sun_position(22.5431, 114.0579, datetime(2026, 12, 6, 12, tzinfo=ZoneInfo("Asia/Shanghai")))
    assert 0 <= result["azimuth"] <= 360
    assert -90 <= result["elevation"] <= 90
