"""Open-Meteo client with a small SQLite response cache."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

HOURLY_VARIABLES = [
    "temperature_2m", "relative_humidity_2m",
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
        key = hashlib.sha256(
            json.dumps(params, sort_keys=True).encode("utf-8")
        ).hexdigest()
        if self.cache:
            cached = self.cache.get(key)
            if cached is not None:
                cached["_cache_hit"] = True
                return cached

        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.get(self.base_url, params=params)
                response.raise_for_status()
                payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise WeatherFetchError(f"{model}: {exc}") from exc

        if "hourly" not in payload or "time" not in payload["hourly"]:
            raise WeatherFetchError(f"{model}: API response did not contain hourly data")

        payload["_cache_hit"] = False
        payload["_retrieved_at"] = datetime.now(timezone.utc).isoformat()
        if self.cache:
            self.cache.put(key, payload)
        return payload
