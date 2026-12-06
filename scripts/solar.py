"""Solar event and sun-position helpers."""
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from astral import Observer
from astral.sun import azimuth, elevation, sun


def solar_events(latitude: float, longitude: float, day: date, timezone_name: str) -> dict:
    tz = ZoneInfo(timezone_name)
    observer = Observer(latitude=latitude, longitude=longitude)
    events = sun(observer, date=day, tzinfo=tz)
    sunset = events["sunset"]
    sample = sunset - timedelta(minutes=30)
    return {
        "sunrise": events["sunrise"],
        "sunset": sunset,
        "civil_dawn": events["dawn"],
        "civil_dusk": events["dusk"],
        "sunset_azimuth": float(azimuth(observer, sample)),
        "sunset_elevation_30m_before": float(elevation(observer, sample)),
        "observer": observer,
    }


def sun_position(latitude: float, longitude: float, when: datetime) -> dict:
    observer = Observer(latitude=latitude, longitude=longitude)
    return {
        "azimuth": float(azimuth(observer, when)),
        "elevation": float(elevation(observer, when)),
    }
