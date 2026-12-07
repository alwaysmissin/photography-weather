# Data sources and scoring

## Open-Meteo

- [Forecast API](https://open-meteo.com/en/docs) for the current and future dates.
- [Historical Forecast API](https://open-meteo.com/en/docs/historical-forecast-api) for past dates. These fields are model records.
- Default models are `ecmwf_ifs`, `ncep_gfs_seamless`, and `icon_seamless`. The CLI batches the coordinates per model and requests the nearest native grids. The cache key includes the endpoint and query.
- Hourly fields include cloud layers and total cloud, weather code, precipitation probability and amount, 10 m wind and gust, visibility, radiation, temperature and humidity. Amounts and gust maxima describe the hour ending at the given timestamp. Coverage and variable availability vary by model and date.
- Respect current Open-Meteo terms and attribution.

## Sampling and scoring

- Sunrise and sunset sample three lines centered on the solar event azimuth at offsets 0° and ±5°. Sample distances are 15, 30, 45, 60, 80, 100, 150, 200, 250 and 300 km. The view estimate uses the lower solar limb and a spherical Earth with an effective radius of 7/6 times the physical radius. For low cloud, look for plausible overlap with the first 3 km above the sea-level reference, allowing for coarse model grids. Use hourly interpolation near the event and sample every five minutes over the 20-minute visibility window.
- The solar scene score blends 60% circular-disc visibility and 40% twilight color. The strongest eligible low-cloud sample drives the visibility penalty, with larger angular offsets downweighted. Area mid/high cloud contributes to the color score. These are heuristic indices.
- Daylight scenes sample eight directions at 15, 50 and 100 km, with an optional directional corridor for clear views. Soft light favors broadly uniform cloud near 85% total coverage. Clear views reward the lower quartile of regional visibility and penalize median low cloud.
- The total blends 60% scene conditions and 40% local shooting conditions. The latter uses rain, wind, gust and, when available, visibility. The reported total is the median across models with sufficient local and regional data. With a single model or a gap of 20 points or more, confidence is low. Exclude hazardous intervals from time recommendations. An applicable verified official warning overrides the numeric result.

## Observation checks

- For Shenzhen, see the [local satellite viewer](https://weather.sz.gov.cn/qixiangfuwu/qixiangjiance/weixingyuntu/index.html) and [official warning page](https://weather.sz.gov.cn/qixiangfuwu/yujingfuwu/tufashijianyujing/index.html).
- In the Himawari sector use [CIRA SLIDER](https://slider.cira.colostate.edu/?sat=himawari) or NOAA's [Himawari archive](https://registry.opendata.aws/noaa-himawari/) where useful. For a historical check, use the scan closest to the event in UTC. Distinguish a clear cloud-mask pixel from a missing cloud-top retrieval. Use imagery with suitable coverage elsewhere.
- For the 2026-12-05 Qianhai regression, the [17:30 local cloud mask](https://noaa-himawari9.s3.amazonaws.com/AHI-L2-FLDK-Clouds/2026/12/05/0930/AHI-CMSK_v1r1_h09_s202612050930208_e202612050939402_c202612050945198.nc) and [cloud-top data](https://noaa-himawari9.s3.amazonaws.com/AHI-L2-FLDK-Clouds/2026/12/05/0930/AHI-CHGT_v1r1_h09_s202612050930208_e202612050939402_c202612050945198.nc) showed patchy clouds around 15–30 km and mostly clear or probably clear samples around 45–100 km. The historical models had a low-cloud signal around 100 km at 17:00. These sources alone do not locate the actual obstruction.
