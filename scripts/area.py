"""Sampling geometry and area scores for the supported photography scenes."""
from __future__ import annotations

from datetime import timedelta
from math import asin, atan2, cos, degrees, radians, sin, tan
from statistics import mean, median

try:
    from .solar import sun_position
except ImportError:
    from solar import sun_position


SCENES = ("sunset", "sunrise", "soft-light", "clear-view")
SOLAR_SCENES = {"sunset", "sunrise"}
SOLAR_DISTANCES = (15, 30, 45, 60, 80, 100, 150, 200, 250, 300)
AREA_DISTANCES = (15, 50, 100)
CLOUD_FIELDS = ("cloud_cover_low", "cloud_cover_mid", "cloud_cover_high", "cloud_cover")
EARTH_KM = 6371
EFFECTIVE_EARTH_KM = EARTH_KM * 7 / 6


def destination(latitude, longitude, bearing, distance):
    lat, heading = radians(latitude), radians(bearing)
    arc = distance / EARTH_KM
    target = asin(sin(lat) * cos(arc) + cos(lat) * sin(arc) * cos(heading))
    longitude += degrees(atan2(sin(heading) * sin(arc) * cos(lat), cos(arc) - sin(lat) * sin(target)))
    return round(degrees(target), 5), round((longitude + 180) % 360 - 180, 5)


def sample_points(latitude, longitude, scene, bearing):
    if scene in SOLAR_SCENES or (scene == "clear-view" and bearing is not None):
        directions = [(0, bearing), (-5, bearing - 5), (5, bearing + 5)]
    else:
        directions = [(None, bearing) for bearing in range(0, 360, 45)]
    distances = SOLAR_DISTANCES if scene in SOLAR_SCENES else AREA_DISTANCES
    points = [{"latitude": latitude, "longitude": longitude, "distance_km": 0,
               "bearing": None, "offset": None}]
    for offset, direction in directions:
        for distance in distances:
            lat, lon = destination(latitude, longitude, direction, distance)
            points.append({"latitude": lat, "longitude": lon, "distance_km": distance,
                           "bearing": direction % 360, "offset": offset})
    return points


def candidate_windows(scene, solar, now, start, end):
    if scene in SOLAR_SCENES:
        event = solar[scene]
        if event is None or (start is not None and not start <= event < end):
            return []
        before, after = (40, 20) if scene == "sunset" else (30, 40)
        first, last = event - timedelta(minutes=before), event + timedelta(minutes=after)
        return [(max(start, first), min(end, last))] if start else [(first, last)]

    first, last = solar["sunrise"], solar["sunset"]
    if first is None or last is None:
        first, last = solar["day_start"], solar["day_end"]
    if start:
        first, last = max(first, start), min(last, end)
    first = max(first, now) if first.date() == now.date() else first
    hour = first.replace(minute=0, second=0, microsecond=0)
    if hour < first:
        hour += timedelta(hours=1)
    windows = []
    while hour + timedelta(hours=1) <= last:
        stop = hour + timedelta(hours=1)
        if sun_position(*solar["coordinates"], hour + timedelta(minutes=30))["elevation"] > 0:
            windows.append((hour, stop))
        hour = stop
    return windows


def row_index(hourly):
    fields = {key: values for key, values in hourly.items() if key != "time"}
    return {stamp: {key: values[i] if i < len(values) else None for key, values in fields.items()}
            for i, stamp in enumerate(hourly.get("time", []))}


def hourly_row(index, instant):
    return index.get(instant.strftime("%Y-%m-%dT%H:%M"), {})


def interpolate(index, instant, field):
    left = instant.replace(minute=0, second=0, microsecond=0)
    a = hourly_row(index, left).get(field)
    if instant == left:
        return a
    b = hourly_row(index, left + timedelta(hours=1)).get(field)
    return None if a is None or b is None else a + (b - a) * (instant - left).total_seconds() / 3600


def distinct_grids(samples):
    return {sample["grid"]: sample for sample in reversed(samples)}.values()


def band(distance):
    if distance <= 30:
        return "15–30"
    if distance <= 80:
        return "45–80"
    if distance <= 150:
        return "100–150"
    return "200–300"


def ray_height(distance, elevation):
    """Approximate height of the unobstructed lower limb above a sea-level Earth."""
    angle = max(0, elevation - 0.266)
    return distance * tan(radians(angle)) + distance ** 2 / (2 * EFFECTIVE_EARTH_KM)


def solar_score(samples, scene, event, coordinates):
    direction = -1 if scene == "sunset" else 1
    moments = [event + timedelta(minutes=minute * direction) for minute in (0, 5, 10, 15, 20)]
    positions = [sun_position(*coordinates, instant) for instant in moments]
    corridor = list(distinct_grids(samples))
    low_cells = {}
    bands = {}
    for sample in corridor:
        point = sample["point"]
        distance = point["distance_km"]
        for instant, position in zip(moments, positions):
            if ray_height(distance, position["elevation"]) > 3:
                continue
            low = interpolate(sample["hourly"], instant, "cloud_cover_low")
            if low is not None:
                bands.setdefault(band(distance), []).append(low)
                separation = abs((point["bearing"] - position["azimuth"] + 180) % 360 - 180)
                weight = 1 if separation <= 2.5 else 0.65
                weighted_low = low * weight
                if sample["grid"] not in low_cells or weighted_low > low_cells[sample["grid"]][0]:
                    low_cells[sample["grid"]] = (weighted_low, distance)

    mid_high = []
    for sample in corridor:
        mid = interpolate(sample["hourly"], event, "cloud_cover_mid")
        high = interpolate(sample["hourly"], event, "cloud_cover_high")
        if mid is not None and high is not None:
            mid_high.append((mid, high))

    evidence = {name: [round(min(values)), round(max(values))] for name, values in bands.items()}
    if len(low_cells) < 2 or len(mid_high) < 2 or len(bands) < 2:
        return None, {"low_cloud_by_distance": evidence, "reasons": ["广域低云或中高云样本不足"]}
    worst, distance = max(low_cells.values())
    mid, high = (mean(values) for values in zip(*mid_high))
    disk = round(100 - 0.85 * worst)
    glow = round(max(0, 85 - 0.55 * abs(mid - 40) - 0.60 * abs(high - 55) - 0.30 * worst))
    obstruction = (f"视线低云影响最大的位置约为 {distance} 公里"
                   if worst else "可进入视线的取样网格低云为 0%")
    return round(0.60 * disk + 0.40 * glow), {
        "disk_visibility": disk, "twilight_color": glow, "low_cloud_by_distance": evidence,
        "weighted_obstruction": round(worst), "strongest_distance_km": distance,
        "reasons": [obstruction, f"区域中云约 {mid:.0f}%，高云约 {high:.0f}%"],
    }


def daylight_score(samples, scene, instant):
    values = []
    field = "cloud_cover" if scene == "soft-light" else "visibility"
    for sample in distinct_grids(samples):
        row = hourly_row(sample["hourly"], instant)
        primary = row.get(field)
        low = row.get("cloud_cover_low")
        if primary is not None and (scene == "soft-light" or low is not None):
            values.append((primary, low))
    if len(values) < 2:
        return None, {"reasons": ["广域云量或能见度样本不足"]}
    primary = [value for value, _ in values]
    central = median(primary)
    spread = max(primary) - min(primary)
    if scene == "soft-light":
        score = 100 - 0.95 * abs(central - 85) - 0.30 * spread
        reasons = [f"区域总云量中位数 {central:.0f}%", f"网格总云量相差 {spread:.0f} 个百分点"]
    else:
        visibility = sorted(primary)[(len(primary) - 1) // 4] / 1000
        low = median(value for _, value in values)
        score = 0.75 * min(100, visibility * 4) + 0.25 * (100 - low)
        reasons = [f"区域偏低能见度约 {visibility:.1f} 公里", f"区域低云中位数 {low:.0f}%"]
    return round(max(0, min(100, score))), {"reasons": reasons, "valid_grids": len(values)}
