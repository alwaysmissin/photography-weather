---
name: photography-weather
description: Find the camera position and viewing direction from a photograph (机位发现、这是在哪拍的、找同款机位、复拍). Use for photo geolocation, a photograph shared alone in this skill, managing a personal photography profile (个人摄影画像、器材、偏好题材), or outdoor photography weather planning for sunrise, sunset, overcast soft light and clear distant views.
license: MIT
---

# Photography Weather Skill

For a photograph shared alone in this skill or a request to find a viewpoint, start with camera discovery. Follow explicit requests about the photo in preference to this default. For weather alone, go directly to weather planning.

## Personal photography profile

For profile requests and personalized shoot planning, read `~/.config/photography-weather/profile.md` if present. Use the current request first, then the profile to suggest subjects, lenses, exposure settings and compatible filters. Respect aperture limits at the chosen focal length. Treat missing details as unknown. Keep the profile private and never use it as location evidence or to change weather scores.

When asked to save or update the profile, create it with owner-only access if needed. Use Markdown sections for 相机, 镜头, 滤镜 and 喜欢的题材. Edit only the requested entries and preserve other notes. For profile management alone, skip camera discovery and weather retrieval.

When adding lens specifications, confirm the exact variant if the shorthand is ambiguous. Look up public model names only and cite the manufacturer's specifications. Record maximum and minimum apertures at both ends of a variable-aperture zoom. Do not infer intermediate limits from the endpoints.

## Camera discovery

1. Inspect the image and any location hints. With a readable attachment, run `uv run scripts/discover.py "/absolute/path/to/photo.jpg"` from this skill directory once per photo. It creates a private temporary case directory with a candidate board and local metadata, crops and OCR. Check `intake/intake.md` for partial failures. With only a preview, use visible clues and public maps directly. Request the original only when it would resolve a specific uncertainty.
2. **Keep the photo and all derivatives local by default.** Public geographic queries and local matching against downloaded imagery are allowed. If uploading would materially help, name the service, exact image or crop and purpose, then wait for explicit permission. This also applies to browser uploads. For an approved search use only the named file and recipient as described in [search](geo-sleuth/references/search.md).
3. Follow [the camera-location workflow](geo-sleuth/workflow.md) using the printed case directory as the working directory and the printed GEO_ROOT for tools. For preview-only cases skip file-dependent steps. Treat EXIF as a lead. Locate the **camera**, distinguish it from the visible subject, and check foreground alignment, relative bearings, skyline or street-level features. Never use the weather default location as a geographic clue.
4. Answer in Chinese by default. Give the supported viewpoint or area, direction from true north if known, confidence, relevant alternatives and the strongest evidence. Distinguish embedded GPS from verified position. Link available comparison images and a map (WGS84, e.g. `https://www.openstreetmap.org/?mlat=LAT&mlon=LON`). Give an error radius only when measured or bounded by evidence. If only the subject is identified, say so and explain what would narrow the camera location.
5. For a requested reshoot forecast, use the verified **camera** coordinates in WGS84 and its IANA zone. Supply all of `--location`, `--lat`, `--lon`, `--timezone`, local `--date` and the requested scene to the weather command below from the skill root. Pass a verified true bearing only for `clear-view`. For multiple plausible viewpoints, label forecasts per candidate. With no supported site, resolve the location first.

## Weather planning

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
