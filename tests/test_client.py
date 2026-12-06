from scripts.weather_client import SQLiteCache


def test_sqlite_cache_roundtrip(tmp_path):
    cache = SQLiteCache(tmp_path / "cache.sqlite3", ttl_seconds=60)
    cache.put("abc", {"hourly": {"time": ["2026-12-06T17:00"]}})
    assert cache.get("abc")["hourly"]["time"][0] == "2026-12-06T17:00"
