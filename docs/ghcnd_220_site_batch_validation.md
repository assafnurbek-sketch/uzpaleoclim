# UzPaC — Batch NOAA GHCN-Daily / ERA5 validation for 220 sites

**Scope:** independent instrumental station/grid comparison for the 220 records in `data/uzb_archaeological_sites.json`. This is not ancient-proxy calibration and does not change production formulas.

## Reproducible workflow

The `GHCN-Daily 220-site archive coverage screen` workflow first downloads the NOAA station inventory once and writes its checksum. The batch validator then reuses that exact inventory file:

```bash
python scripts/audit_ghcnd_220_site_inventory.py \
  --output-dir ./artifacts/ghcnd-220-site-screen

python -m scripts.validate_ghcnd_era5_220_sites \
  --registry data/uzb_archaeological_sites.json \
  --inventory ./artifacts/ghcnd-220-site-screen/ghcnd-inventory.txt \
  --output-dir ./artifacts/ghcnd-era5-220-validation \
  --start 1950-01-01 --end 2025-12-31
```

The script selects the nearest station with nominal inventory-year overlap independently for each site and element (TMAX, TMIN, PRCP), within 250 km. It downloads each unique selected station CSV once and reuses it for every site-element assignment. The expected count from the preceding inventory screen is 46 unique station IDs; the actual count is recalculated from the current NOAA inventory and recorded rather than hard-coded.

ERA5 daily maximum temperature, minimum temperature and precipitation are fetched from Open-Meteo's Historical Weather API using `models=era5`, `timezone=UTC`, and batches of at most five registry coordinates. Requests are divided into 25-year chunks. Raw JSON responses are retained with SHA-256 checksums. The API supports comma-separated multiple coordinates and returns a list of location records; the script validates response count and preserves request order.

## NOAA daily CSV and quality control

The NOAA by-station CSV fields are:

`ID,DATE,ELEMENT,DATA_VALUE,M_FLAG,Q_FLAG,S_FLAG,OBS_TIME`

- GHCN-Daily TMAX/TMIN are stored in tenths of °C; PRCP is stored in tenths of mm. Values are converted to °C and mm.
- Blank `DATA_VALUE` and `-9999` are missing and excluded.
- Only blank `Q_FLAG` values pass the primary quality screen. Nonblank quality flags are excluded.
- `M_FLAG` is element-specific and is not a generic validity flag:
  - PRCP `A`: multi-day accumulation; excluded from single-day PRCP metrics.
  - PRCP `P`: missing presumed zero; excluded because it is not an observed zero.
  - PRCP `T`: trace amount without an exact numeric total; counted and excluded from numeric PRCP metrics.
  - TMAX/TMIN `L`: lagged temperature; excluded from temperature metrics.
  - Other measurement flags (including PRCP `B`/`D` and temperature `H`) are retained and preserved, not blanket-rejected.
- `S_FLAG` is retained; it is not used as a quality rejection.
- All duplicate station-date-element keys are excluded rather than choosing a record arbitrarily.
- No missing observation is interpolated, filled or synthesized.

## Matching and statistics

GHCN dates are joined to ERA5 UTC calendar dates by the published date label. NOAA `OBS_TIME` is local station HHMM and is retained/audited, but no automatic UTC conversion or day shift is applied: OBS_TIME alone does not establish each element's complete 24-hour observation window. These are nominal-date comparisons, not fully synoptic-window-aligned validation.

For every site-element assignment:

- Bias = mean(ERA5 − station).
- MAE = mean(abs(ERA5 − station)).
- RMSE = sqrt(mean((ERA5 − station)²)).
- Pearson r is calculated from paired daily values.
- Valid-day coverage is reported against both finite ERA5 days and all calendar days in the selected interval.
- Pearson r is null for fewer than two pairs or a constant series; all metrics are null when there are no pairs.

Each site-element can have a different nearest station. The workflow does not average station series together or transfer a station value to an archaeological site as if it were a site observation.

## Distance, elevation and coordinate provenance

Station distance is calculated from the registry coordinate to NOAA station metadata coordinates; if station metadata is unavailable, the official station-inventory coordinates are used and this fallback is labelled.

`delta_z_station_minus_era5_dem_m` = NOAA station elevation − Open-Meteo ERA5 API DEM elevation. This is **not** the elevation difference to a surveyed archaeological trench or monument. The registry does not currently provide measured site elevations for this 220-site batch.

All site coordinates are inherited from `data/uzb_archaeological_sites.json` and are not independently re-verified by this workflow. The site's `classification_status` and `region_id` are carried through as separate metadata; regional classification status is not interpreted as coordinate verification.

## Outputs

- `station_assignment_220_sites.csv`: one selected station per site-element, inventory overlap, distance, elevation and assignment status.
- `station_era5_metrics_220_sites.csv`: Bias, MAE, RMSE, Pearson r and valid-day coverage.
- `station_coverage_220_sites.csv`: calendar/ERA5 denominators, paired days, actual station days and rejected QC/measurement flag counts.
- `station_era5_matched_daily_220_sites.csv`: paired daily values and retained flags.
- `station_obs_time_audit_220_sites.csv`: station-element OBS_TIME distributions.
- `station_validation_report_220_sites.md`: human-readable summary, methods and limitations.
- `station_validation_manifest_220_sites.json`: source URLs, SHA-256 hashes, request details, output hashes, errors and metric definitions.
- `eto_validation_status.json`: explicit ET0 status.
- `raw/ghcnd_by_station/`: original NOAA station CSVs.
- `raw/era5_batches/`: original ERA5 API batch responses.

## ET0 is not validated

**NOT VALIDATED.** This workflow compares only GHCN-Daily TMAX/TMIN/PRCP. It does not acquire independent station humidity/dewpoint, wind and radiation/sunshine observations required for independent FAO-56 Penman–Monteith ET0 validation.

## Scientific limitations

1. ERA5 is gridded model reanalysis, not a station observation.
2. A nearby station may be unrepresentative because of elevation, terrain, exposure, land cover, relocation or instrument changes.
3. Same-date pairing may contain a daily-boundary mismatch between local station observations and UTC ERA5 aggregation.
4. Inventory first/last years are nominal station-element periods, not proof of daily completeness; actual accepted and paired day counts are reported.
5. Precipitation is intermittent and skewed; daily aggregate scores should later be supplemented with wet-day, seasonal and monthly diagnostics.
6. This is instrumental station/grid consistency testing only. It does not validate ancient proxy transfer functions or palaeoclimate reconstructions.
7. No source registry records, archaeological identities, production formulas or existing scientific results are changed.

## References

- NOAA GHCN-Daily documentation: https://www.ncei.noaa.gov/pub/data/cdo/documentation/GHCND_documentation.pdf
- NOAA AWS Open Data: https://noaa-ghcn-pds.s3.amazonaws.com/
- Open-Meteo Historical Weather API: https://open-meteo.com/en/docs/historical-weather-api
- Open-Meteo API specifies that multiple latitude/longitude coordinates may be comma-separated and returns a list of location structures for multiple locations.
