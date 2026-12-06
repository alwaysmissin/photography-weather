# Data sources and caveats

## Open-Meteo Forecast API

- Endpoint: https://api.open-meteo.com/v1/forecast
- Documentation: https://open-meteo.com/en/docs
- v0.1 requests one model per HTTP call so that failures and model identities remain explicit.
- Model identifiers configured by default: `ecmwf_ifs`, `ncep_gfs_seamless`, `icon_seamless`.
- Model coverage, available variables and forecast horizons vary by location and time. If a model request fails, the report records the failure rather than replacing missing values with zero.
- Free API use is subject to Open-Meteo's current terms, attribution and usage limits. Review the current terms before commercial or high-volume use.

Variables requested:
`cloud_cover`, `cloud_cover_low`, `cloud_cover_mid`, `cloud_cover_high`,
`precipitation_probability`, `precipitation`, `wind_speed_10m`,
`wind_direction_10m`, `wind_gusts_10m`, `visibility`,
`shortwave_radiation`, `direct_radiation`, `diffuse_radiation`,
`temperature_2m`, `relative_humidity_2m`.

## Windy

No Windy endpoint is enabled in v0.1. Do not scrape the Windy website or assume that a personal/free key permits automated use. Add a provider adapter only after checking current API products, terms and credentials.

## Forecast limitations

Point forecasts represent model grid cells, not the exact conditions at a shoreline, hilltop or between buildings. A point forecast cannot determine cloud cover on the western horizon. Satellite imagery, radar, local observations and a second nearby point are valuable additions for later versions.
