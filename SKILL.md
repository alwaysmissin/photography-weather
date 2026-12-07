---
name: photography-weather
description: Compare outdoor photography locations and times using regional weather models. Use for sunrise, sunset, overcast soft light, and clear distant views, including horizon cloud obstruction, precipitation, wind, and visibility.
license: MIT
---

# Photography Weather Skill

Use when the user asks whether, when, or where to photograph landscapes based on weather.

## Run

From the skill directory, use uv with Python 3.10 or newer. Fresh model data requires access to Open-Meteo.

```bash
uv run --locked --no-dev python scripts/main.py --date YYYY-MM-DD --scene sunset
uv run --locked --no-dev python scripts/main.py --scene clear-view --start 09:00 --end 15:00 --quiet
```

Scenes are `sunrise`, `sunset`, `soft-light`, and `clear-view`. The default site is central Shenzhen (22.5431, 114.0579, Asia/Shanghai). Resolve other sites to coordinates and an IANA timezone and pass `--lat`, `--lon`, and `--timezone`. The location label only affects the report name. Use `--azimuth` for a directional distant view, measured clockwise from true north. For times without a fixed solar event, the CLI ranks full daylight hours, optionally within both `--start` and `--end`. Use `--quiet` for all models, candidate scores, sample coordinates, and hourly grid data.

## Workflow

1. Choose the scene from the photographic goal. Compare candidate sites using the same scene and date. Use other scenes separately when the user has different goals.
2. Review the recommended window, model range, strongest scoring factors, and data coverage. Keep missing variables distinct from zero. An elapsed solar event is a review for that day. A newer recommendation requires a new day or scene.
3. For sunrise and sunset, inspect the low-cloud distance bands and separate circular-disc visibility from twilight color. The CLI samples to 300 km along the solar corridor and estimates which low clouds could enter the view. For other scenes, inspect the regional cloud or visibility distribution and local weather.
4. For a trip decision, prioritize locally applicable official hazardous-weather warnings. Pass a verified warning with `--warning` when a machine-readable override is useful. Include the issuing authority, area, and validity time in the response.
5. Near the event and for retrospective requests, check satellite imagery or available cloud-mask and cloud-top products for the relevant time and corridor. Use a direct observation source when available, report image time and coverage, and explain agreement or conflict with the model. If observations are unavailable, say what was unavailable. Keep the numeric model score for comparison and update the recommendation in prose using the observed evidence.
6. Report the place, local date, suggested time, scene and overall score, model range, and practical risks. Give the two conditions most relevant to the decision. Use original per-model retrieval times for cached data. If a score is unavailable, preserve any usable field values and explain the missing evidence.

Scores are empirical planning aids. The solar geometry is approximate. It does not determine cloud base or thickness, the actual terrain horizon, or which individual cloud obscured the Sun. See [data sources and scoring](references/data-sources.md).
