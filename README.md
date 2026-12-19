# Photography Weather

Find where a photo was taken and plan outdoor shoots with hourly forecasts and solar-event calculations. Use it as an [Agent Skill](SKILL.md) or run the Python CLI directly. The default Markdown report is in Chinese.

## Find a camera position

Share a photograph in the skill, or ask “这张照片是在哪拍的？帮我找机位和拍摄方向。” For a reshoot, add a date and scene, for example “这个机位明天适合拍日落吗？” The agent checks scene geometry against maps and available imagery. It reports the camera position or plausible area, supporting evidence and any competing viewpoints.

To start an investigation from the installed directory, run

```bash
uv run scripts/discover.py "/path/to/photo.jpg"
```

This prepares local EXIF, crops, OCR and a candidate board in a separate temporary directory for each run. The agent then uses the [location workflow](geo-sleuth/workflow.md) to compare candidates. A preview without EXIF can still be investigated from visual clues.

Python 3.10+, uv and curl are required. Each location tool uses its own inline dependencies. First use may download OCR packages or, for advanced satellite and street-view ranking, model weights. Run `uv run geo-sleuth/scripts/doctor.py` for diagnostics. Optional reverse search uses Chrome or Playwright Chromium.

Images and crops stay local by default. The agent may query public maps and download comparison imagery. Before any reverse image upload, it specifies the file, recipient and purpose and waits for permission.

## Personal photography profile

Ask the skill to save your gear and favorite subjects, or edit `~/.config/photography-weather/profile.md` directly. Use Markdown headings for 相机 (camera bodies), 镜头 (lenses), 滤镜 (filters) and 喜欢的题材 (favorite subjects).

For example, ask “帮我补全镜头的光圈范围，记录变焦镜头两端的最大和最小光圈。” The skill can check manufacturer specifications and use the recorded limits when suggesting exposure settings. Lens thread sizes and filter diameters help it suggest compatible combinations.

The file lives outside the repository and the skill installation. The skill uses it for personalized shooting suggestions. The weather CLI does not read it.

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

[MIT](LICENSE). The bundled [geo-sleuth](geo-sleuth/UPSTREAM.md) tools include their [MIT notice](geo-sleuth/LICENSE).
