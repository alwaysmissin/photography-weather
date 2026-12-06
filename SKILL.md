---
name: photography-weather
description: Analyze weather for outdoor photography. Retrieve hourly cloud layers, precipitation, wind and visibility; compare forecast models; calculate sunrise, sunset, solar azimuth and elevation; estimate sunset and photography suitability. Use when planning sunrise, sunset, landscape, coastal or street photography.
license: MIT
---

# Photography Weather Skill

Use this skill when the user asks whether, when, or where to photograph outdoors based on weather.

## Runtime

Run from the skill directory with `uv` and Python 3.10 or newer. Fresh forecasts require access to the Open-Meteo API.

```bash
uv run --locked --no-dev python scripts/main.py --date YYYY-MM-DD
```

The default location is central Shenzhen (22.5431, 114.0579) in `Asia/Shanghai`. For any other site, supply `--lat`, `--lon`, and `--timezone`. `--location` only sets the report label.

## Workflow

1. Resolve the requested place to latitude/longitude and IANA timezone. If coordinates are unknown, ask the user or use an available geocoding tool; do not invent coordinates for a specific venue.
2. Run the CLI for the requested date and location. Add `--quiet` to read complete JSON, including each model's hourly window and retrieval time. The CLI's weather window is centered on sunset. For sunrise or another time of day, use the relevant hourly forecasts and solar events instead of applying the sunset score.
3. Check model errors, missing variables, and whether the requested date has hourly data. Keep missing values distinct from measured zero values.
4. Compare model values at matching local times. Report ranges and highlight disagreements that could affect the shoot.
5. Explain sunset potential separately from practical shooting suitability.
6. State the retrieval time and uncertainty. Include the forecast issue time when the provider supplies it. For cached results, use each model's original retrieval time.
7. For safety-critical weather (thunderstorms, heavy rain, strong gusts), prioritize warnings and do not let a weighted score override the risk.

## Interpretation rules

- Cloud cover values are percentages. Analyze low, mid and high clouds separately; total cloud cover alone is insufficient.
- A potentially photogenic sunset often needs illuminated mid/high cloud with a sufficiently open western horizon. Cloud percentages at one point do not describe the entire western sky or cloud optical thickness.
- Precipitation probability and precipitation amount are different quantities. Show both when available.
- Visibility is reported in metres by Open-Meteo; convert to kilometres for human-readable output.
- Wind speed and gusts are in km/h by default. Mention gusts for tripod stability.
- Solar azimuth is measured clockwise from true north. The CLI's sunset azimuth and elevation are sampled 30 minutes before sunset.
- The v0.1 sunset score is an explainable heuristic, not a validated probability of seeing a red sky. Do not describe it as a probability.

## Output

Report:
- location, coordinates, timezone, requested date and retrieval time;
- sunrise, sunset, civil twilight and solar azimuth 30 minutes before sunset;
- hourly low/mid/high/total cloud, precipitation probability/amount, wind/gust and visibility near sunset;
- each model's sunset-potential and suitability score;
- model agreement / disagreement and any model fetch failures;
- a concise recommendation with best arrival window and explicit caveats.

## Data sources

The CLI uses the Open-Meteo Forecast API. See [data sources](references/data-sources.md) for model identifiers, available variables, and provider limitations.
