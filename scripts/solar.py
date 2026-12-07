"""Solar event and sun-position helpers."""
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from astral import Observer
from astral.sun import azimuth, dawn, dusk, elevation, sunrise, sunset


def solar_events(latitude: float, longitude: float, day: date, timezone_name: str) -> dict:
    tz = ZoneInfo(timezone_name) if isinstance(timezone_name, str) else timezone_name
    observer = Observer(latitude=latitude, longitude=longitude)
    events = {}
    for name, calculate in (("sunrise", sunrise), ("sunset", sunset),
                            ("civil_dawn", dawn), ("civil_dusk", dusk)):
        try:
            events[name] = calculate(observer, date=day, tzinfo=tz)
        except ValueError:
            events[name] = None
    event = events["sunset"]
    sample = event - timedelta(minutes=30) if event else None
    return {
        **events,
        "sunset_azimuth": float(azimuth(observer, sample)) if sample else None,
        "sunset_elevation_30m_before": float(elevation(observer, sample)) if sample else None,
        "observer": observer,
    }


def sun_position(latitude: float, longitude: float, when: datetime) -> dict:
    observer = Observer(latitude=latitude, longitude=longitude)
    return {
        "azimuth": float(azimuth(observer, when)),
        "elevation": float(elevation(observer, when)),
    }
