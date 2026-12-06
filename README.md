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
- Markdown and JSON reports
- Offline unit tests

## Setup

Install [uv](https://docs.astral.sh/uv/getting-started/installation/). Run the commands below from the directory containing `SKILL.md`. The project requires Python 3.10 or newer and network access to Open-Meteo for uncached forecasts. uv creates `.venv` and installs the locked dependencies on first run.

## Run

```bash
# Shenzhen default, today's local date
uv run --locked --no-dev python scripts/main.py

# Specify a date
uv run --locked --no-dev python scripts/main.py --date YYYY-MM-DD

# More precise location, e.g. a coastal viewpoint
uv run --locked --no-dev python scripts/main.py --date YYYY-MM-DD \
  --location "深圳湾公园" --lat 22.514 --lon 113.973 \
  --timezone Asia/Shanghai

# Save complete machine-readable output
mkdir -p output
uv run --locked --no-dev python scripts/main.py --json output/report.json

# Choose models explicitly
uv run --locked --no-dev python scripts/main.py --models ecmwf_ifs,ncep_gfs_seamless,icon_seamless
```

Replace `YYYY-MM-DD` with a local date within the selected models' forecast horizon. Supply latitude, longitude and an IANA timezone for the shooting location. `--location` only sets the display name. The default location is central Shenzhen in `Asia/Shanghai`.

Edit [config/settings.yaml](config/settings.yaml) to change the defaults, or copy it to `config/settings.local.yaml` and pass `--config config/settings.local.yaml`. The default SQLite cache lives at `.cache/weather.sqlite3` and reuses responses for 30 minutes. See [data sources](references/data-sources.md) for model coverage and usage terms.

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
- No satellite imagery or precipitation radar.
- Sunset score is a heuristic, not a calibrated probability.
- Point forecast cloud values do not reveal the western horizon's actual cloud wall.
- Forecast model coverage and variable availability vary by region and date.
- Do not use this tool as a severe-weather safety authority.

## License

[MIT](LICENSE)
