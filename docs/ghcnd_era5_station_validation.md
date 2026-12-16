# UzPaC — NOAA GHCN-Daily / ERA5 station validation

**Status:** implementation and reproducible workflow proposed on an isolated branch; no production formula, source dataset or registry is modified.

## Scope

The workflow downloads four named NOAA GHCN-Daily per-station CSV files from the public AWS Open Data bucket and compares daily station observations with the ERA5 grid-cell series for Axsikent and Qanqa.

| Station | GHCN-Daily ID | Comparison target | Role |
|---|---|---|---|
| Namangan | \`UZM00038611\` | Axsikent | Primary nearby station |
| Syr-Dar'ja | \`UZM00038583\` | Qanqa | Primary nearby lowland candidate |
| Kokaral | \`UZM00038591\` | Qanqa | Independent nearby candidate |
| Tashkent | \`UZM00038457\` | Qanqa | Regional comparison/control; not the closest station |

The station metadata file is also acquired from AWS Open Data and used to verify the four station IDs and derive coordinates/elevation. Distances and elevation differences are calculated against the requested archaeological-site coordinates and the ERA5 API DEM elevation stored in the ERA5 file; they are not hard-coded.

## Reproducible command

\`\`\`bash
python -m scripts.fetch_era5_daily_sites \
  --start 1950-01-01 --end 2025-12-31 \
  --output-dir ./artifacts/era5-daily

python -m scripts.validate_ghcnd_era5_stations \
  --era5-csv ./artifacts/era5-daily/uzpac_era5_daily_sites_1950_2025.csv \
  --output-dir ./artifacts/ghcnd-era5-validation \
  --start 1950-01-01 --end 2025-12-31
\`\`\`

The GitHub Actions workflow runs the same commands, tests the parser first, and uploads an artifact named \`uzpac-ghcnd-era5-station-validation\`.

## NOAA source format and quality policy

AWS object pattern:

\`https://noaa-ghcn-pds.s3.amazonaws.com/csv/by_station/{STATION_ID}.csv\`

The by-station CSV contains eight fields:

\`ID,DATE,ELEMENT,DATA_VALUE,M_FLAG,Q_FLAG,S_FLAG,OBS_TIME\`

GHCN-Daily stores TMAX/TMIN in tenths of °C and PRCP in tenths of mm. Values are converted to °C and mm only after parsing; raw downloaded files and SHA-256 values are retained.

Rules:

- Only blank \`Q_FLAG\` values pass the primary analysis. Any nonblank quality flag is excluded.
- Blank values and \`-9999\` are treated as missing.
- \`M_FLAG=T\`: trace precipitation has no exact numeric amount. It is counted in the audit and excluded from numeric PRCP metrics; it is not silently converted to zero.
- \`M_FLAG=A\`: multi-day accumulation is excluded from single-day precipitation metrics.
- \`M_FLAG=P\`: missing-presumed-zero is excluded because it is not a measured zero.
- \`M_FLAG=L\`: lagged TMAX/TMIN is excluded from temperature metrics.
- All duplicate station-date-element keys are excluded rather than selecting one record arbitrarily.
- No missing value is interpolated, filled or synthesized.
- Source and measurement flags are retained in the matched daily output.

## OBS_TIME and date matching

NOAA defines \`OBS_TIME\` as the local station time of observation in HHMM format. The script validates and preserves this value, and produces element-specific distributions in \`station_obs_time_audit.csv\`.

The primary comparison joins on the published GHCN date label and ERA5 UTC date label, but does **not** shift dates automatically. An observation time alone does not establish the exact 24-hour accumulation window for every station element. Therefore, the resulting statistics are a nominal-calendar-date comparison, not a fully synoptic-window-aligned validation. A later day-shift sensitivity analysis requires verified station observation-period conventions.

## Statistics

For each station and each of TMAX, TMIN and PRCP, the script reports:

- paired observation count and coverage against available ERA5 days;
- Bias = mean(ERA5 − station);
- MAE = mean(abs(ERA5 − station));
- RMSE = sqrt(mean((ERA5 − station)²));
- Pearson correlation \(r\).

A metric is null when no valid pair exists; Pearson \(r\) is null for fewer than two pairs or a constant series. Stations are reported separately. No Qanqa station values are averaged together or transferred to the site as direct site observations.

## Outputs

- \`station_era5_metrics.csv\` — Bias, MAE, RMSE and Pearson \(r\) for TMAX, TMIN and PRCP.
- \`station_coverage.csv\` — denominator, paired count, coverage, excluded quality/measurement flags, station distance and elevation difference.
- \`station_era5_matched_daily.csv\` — date-level paired observations and retained flags.
- \`station_obs_time_audit.csv\` — local observation-time distributions and date-alignment policy by station/element.
- \`station_validation_report.md\` — human-readable results and limitations.
- \`station_validation_manifest.json\` — raw-source and output SHA-256 hashes, metadata, metric convention, download status and limitations.
- \`eto_validation_status.json\` — explicit separate ET0 status.

## ET0 is not validated by this workflow

The script does not use the ERA5 ET0 column and does not compute an ET0 score. GHCN-Daily TMAX/TMIN/PRCP agreement does not validate FAO-56 Penman–Monteith ET0. A separate ET0 validation requires suitable independent station humidity/dewpoint, wind and radiation or sunshine-duration observations, compatible observation windows, and station metadata.

## Scientific limitations

1. ERA5 is gridded model reanalysis, not a station observation.
2. Station-to-site distance and elevation mismatch are recorded, but do not by themselves prove representativeness.
3. Same-date comparisons may contain day-boundary mismatch because station observations are local-time based and ERA5 is UTC daily.
4. Station relocation, instrument changes, observing-practice changes and source history need separate homogeneity review.
5. Precipitation is intermittent and skewed; daily aggregate scores should later be supplemented with wet-day occurrence, seasonal and monthly diagnostics.
6. This is instrumental station/grid consistency testing. It does not validate ancient proxy transfer functions or archaeological-site palaeoclimate reconstructions.
7. No source observations, production coefficients, formula registry entries or legacy result files are changed.

## References

- NOAA GHCN-Daily documentation: https://www.ncei.noaa.gov/pub/data/cdo/documentation/GHCND_documentation.pdf
- NOAA GHCN-Daily product and DOI 10.7289/V5D21VHZ: https://www.ncei.noaa.gov/products/land-based-station/global-historical-climatology-network-daily
- NOAA AWS Open Data bucket: https://noaa-ghcn-pds.s3.amazonaws.com/
- AWS Open Data Registry: https://registry.opendata.aws/noaa-ghcn/
