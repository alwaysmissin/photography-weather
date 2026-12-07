# Photography Weather

Plan outdoor shoots with hourly forecasts and solar-event calculations. Use it as an [Agent Skill](SKILL.md) or run the Python CLI directly. The default Markdown report is in Chinese.

## Features

- Open-Meteo hourly forecast retrieval
- Low / mid / high / total cloud cover
- Precipitation probability and amount
- Wind, gusts, visibility and solar radiation
- ECMWF IFS / GFS / ICON model comparison (where available)
- Sunrise, sunset, civil twilight, solar azimuth and elevation
- Explainable sunset-potential and shooting-suitability heuristics
- SQLite response cache
- Markdown and JSON reports with time-window rankings
- Offline unit tests

## Setup

Install [uv](https://docs.astral.sh/uv/getting-started/installation/). Run the commands below from the directory containing `SKILL.md`. The project requires Python 3.10 or newer and network access to Open-Meteo for uncached forecasts. uv creates `.venv` and installs the locked dependencies on first run.

## Run

```bash
# Default sunset analysis for central Shenzhen
uv run --locked --no-dev python scripts/main.py

# Compare the sunset corridor at a specific site
uv run --locked --no-dev python scripts/main.py --scene sunset --date 2026-12-05 \
  --location "前海石公园桂湾段" --lat 22.534803 --lon 113.887139 --timezone Asia/Shanghai

# Rank daylight hours for soft light or distant views
uv run --locked --no-dev python scripts/main.py --scene soft-light
uv run --locked --no-dev python scripts/main.py --scene clear-view --start 09:00 --end 15:00 --azimuth 245
```

Use `--scene sunrise` for morning twilight. Use `--quiet` to read all candidate scores and geolocated grid values as JSON, or `--json report.json` to save them. The score combines area conditions and on-site weather. Regional model fields are available for forecast and earlier dates. Look at satellite observations separately when the event is close or has passed.

## Tests

```bash
uv run --locked python -m pytest -q
```

## Install as a user-level Agent Skill

Clone or download the repository and keep the complete directory under the name `photography-weather`. Use the skill directory documented by your client. The client needs to be able to read the files and execute local shell commands.

For clients that support `~/.agents/skills/`:

```bash
mkdir -p ~/.agents/skills
ln -s "$PWD" ~/.agents/skills/photography-weather
```

For Claude Code, a symlink into `~/.claude/skills/` can be used if desired:

```bash
mkdir -p ~/.claude/skills
ln -s "$PWD" ~/.claude/skills/photography-weather
```

Run the symlink command from the directory containing `SKILL.md`. Refresh skills or restart the client if needed, then ask a question such as “明天深圳湾适合拍日落吗？”

## Important limitations

- No Windy API integration in v0.1.
- No geocoding: the user/agent must provide coordinates for specific places.
- The CLI does not ingest satellite imagery or radar. The skill checks observations separately when relevant.
- Sunset score is a heuristic, not a calibrated probability.
- The corridor estimates cloud overlap roughly. It cannot resolve the actual horizon or cloud thickness.
- Forecast model coverage and variable availability vary by region and date.
- Do not use this tool as a severe-weather safety authority.

## License

[MIT](LICENSE)
