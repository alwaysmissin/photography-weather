"""Open-Meteo client with a small SQLite response cache."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import httpx

HOURLY_VARIABLES = [
    "temperature_2m", "relative_humidity_2m", "weather_code",
    "precipitation_probability", "precipitation",
    "cloud_cover", "cloud_cover_low", "cloud_cover_mid", "cloud_cover_high",
    "visibility", "wind_speed_10m", "wind_direction_10m", "wind_gusts_10m",
    "shortwave_radiation", "direct_radiation", "diffuse_radiation",
]
DAILY_VARIABLES = ["sunrise", "sunset"]


class WeatherFetchError(RuntimeError):
    pass


class SQLiteCache:
    def __init__(self, path: str | Path, ttl_seconds: int = 1800):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.ttl_seconds = ttl_seconds
        with sqlite3.connect(self.path) as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS responses "
                "(cache_key TEXT PRIMARY KEY, created REAL NOT NULL, payload TEXT NOT NULL)"
            )

    def get(self, key: str) -> dict | None:
        with sqlite3.connect(self.path) as conn:
            row = conn.execute(
                "SELECT created, payload FROM responses WHERE cache_key=?", (key,)
            ).fetchone()
        if not row or time.time() - row[0] > self.ttl_seconds:
            return None
        return json.loads(row[1])

    def put(self, key: str, payload: dict) -> None:
        with sqlite3.connect(self.path) as conn:
            conn.execute(
                "INSERT OR REPLACE INTO responses VALUES (?, ?, ?)",
                (key, time.time(), json.dumps(payload)),
            )


class OpenMeteoClient:
    def __init__(
        self,
        base_url: str = "https://api.open-meteo.com/v1/forecast",
        timeout: float = 25,
        cache: SQLiteCache | None = None,
    ):
        self.base_url = base_url
        self.timeout = timeout
        self.cache = cache

    def fetch_model(
        self, latitude: float, longitude: float, model: str,
        timezone_name: str = "auto", forecast_days: int = 7,
    ) -> dict[str, Any]:
        params = {
            "latitude": latitude,
            "longitude": longitude,
            "hourly": ",".join(HOURLY_VARIABLES),
            "daily": ",".join(DAILY_VARIABLES),
            "timezone": timezone_name,
            "forecast_days": forecast_days,
            "models": model,
        }
        payload = self._request(params, model)
        if "hourly" not in payload or "time" not in payload["hourly"]:
            raise WeatherFetchError(f"{model}: API response did not contain hourly data")
        return payload

    def fetch_area(self, points, model: str, timezone_name: str, first_day: date, last_day: date) -> dict:
        params = {
            "latitude": ",".join(str(point["latitude"]) for point in points),
            "longitude": ",".join(str(point["longitude"]) for point in points),
            "hourly": ",".join(HOURLY_VARIABLES),
            "timezone": timezone_name,
            "start_date": first_day.isoformat(),
            "end_date": last_day.isoformat(),
            "models": model,
            "cell_selection": "nearest",
        }
        payload = self._request(params, model)
        locations = payload.get("locations")
        if locations is None and len(points) == 1:
            locations = [payload]
        if not isinstance(locations, list) or len(locations) != len(points) or not all(
            isinstance(item, dict) for item in locations
        ):
            raise WeatherFetchError(f"{model}: API returned an unexpected number of locations")
        return {**payload, "locations": locations}

    def _request(self, params: dict, model: str) -> dict:
        fingerprint = {"url": self.base_url, "params": params}
        key = hashlib.sha256(
            json.dumps(fingerprint, sort_keys=True).encode("utf-8")
        ).hexdigest()
        if self.cache:
            cached = self.cache.get(key)
            if cached is not None:
                return {**cached, "_cache_hit": True}

        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.get(self.base_url, params=params)
                response.raise_for_status()
                data = response.json()
        except httpx.HTTPStatusError as exc:
            try:
                detail = exc.response.json().get("reason")
            except (ValueError, AttributeError):
                detail = None
            raise WeatherFetchError(f"{model}: HTTP {exc.response.status_code} {detail or ''}".rstrip()) from exc
        except (httpx.RequestError, ValueError) as exc:
            raise WeatherFetchError(f"{model}: {exc}") from exc

        payload = {"locations": data} if isinstance(data, list) else data
        if not isinstance(payload, dict):
            raise WeatherFetchError(f"{model}: unexpected response type")
        payload["_cache_hit"] = False
        payload["_retrieved_at"] = datetime.now(timezone.utc).isoformat()
        if self.cache:
            self.cache.put(key, payload)
        return payload
