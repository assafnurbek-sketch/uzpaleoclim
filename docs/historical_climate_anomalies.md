# Historical climate anomalies: source and scientific policy

## Legacy S1/S2/S3 audit

The former map endpoint in `app_web.py` read coordinates from
`results/sites_coordinates_only.csv` and stage values named `Stage1`,
`Stage2`, and `Stage3` from `results/all_sites_3stage_anomalies.csv`.
The map exposed these as `S1/S2/S3` and coloured markers using S1 thresholds.

The inspected application code does not define the scientific meaning, units,
reference period, calculation formula, input dataset lineage, uncertainty, or
validation record for those three stages. The producing calculation could not
be traced to a verifiable implementation in the inspected source. Therefore
these values are classified as **UNVERIFIED_LEGACY_OUTPUT**, not climate
anomalies. Their display and API values are disabled; the underlying files are
not deleted or rewritten.

## Historical reanalysis source

The operational anomaly endpoint uses a single coherent model: **ERA5**,
retrieved from the Open-Meteo Historical Weather API. It requests daily mean,
maximum and minimum 2 m temperature and daily precipitation. ERA5 is global,
approximately 0.25 degree (~25 km), and available from 1940 onward according
to the provider documentation. This implementation deliberately restricts its
input validation to 1950 onward to align with the existing UzPaC climate-data
audit and avoids presenting the current incomplete legacy cache as verified.

Primary source: https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels
Provider documentation: https://open-meteo.com/en/docs/historical-weather-api
ERA5 DOI: https://doi.org/10.24381/cds.adbb2d47

ERA5-Land is a separate land-surface reanalysis at approximately 0.1 degree
(~9 km), from 1950 onward. Open-Meteo documents that precipitation is not
available from its ERA5-Land product. Consequently, this version does not
combine ERA5-Land temperature with ERA5 precipitation under one source label.
ERA5-Land soil temperature/moisture and other land variables may be added later
as separate products with separate provenance.

## Anomaly calculations

- Monthly temperature normal: mean of each calendar month's complete daily
  monthly mean temperature over the selected baseline.
- Monthly precipitation normal: mean of each calendar month's complete
  monthly precipitation total over the selected baseline.
- Monthly anomalies: observed monthly value minus the corresponding
  calendar-month normal. Precipitation percentage anomaly is omitted when the
  normal is zero.
- Baseline coverage: at least 80% of baseline years must have a complete month
  for every calendar month and variable.
- Seasonal anomalies: complete DJF, MAM, JJA and SON seasons only. DJF is
  labelled by its January/February year.
- Annual anomalies: complete 12-month years only; temperature is weighted by
  actual month length, precipitation is summed.
- Missing daily values are never filled. Incomplete months and years are not
  silently interpolated or extrapolated.

## Extreme indices

The module reports descriptive ETCCDI-style annual indices: TXx, TNn, Rx1day,
Rx5day, CDD, CWD and R95p. CDD/CWD use a 1 mm/day wet-day threshold. R95p uses
the 95th percentile of wet-day precipitation (>=1 mm) during the selected
baseline at the same grid point. A year is emitted only with 365 or 366 valid
daily records. These are explicitly described as ETCCDI-style diagnostics;
they are not a full ETCCDI conformance claim.

## Not enabled

- SPI is not computed until a reviewed gamma-distribution fitting,
  zero-precipitation treatment, scale aggregation and goodness-of-fit/
  sensitivity tests are implemented.
- SPEI is not computed until a documented climatic water-balance/PET method,
  distribution fitting and validation are implemented. Temperature or ET0
  surrogates are not silently substituted.
- No cave proxy or tree-ring value is converted into temperature or
  precipitation. Calibration requires target-site modern monitoring,
  documented chronology, physically appropriate proxy interpretation,
  independent holdout validation, and uncertainty estimates.
- No pre-1950 paleoclimate reconstruction is produced by this endpoint.

## Output status

`REANALYSIS_DERIVED_DESCRIPTIVE_ANOMALIES_NOT_STATION_OBSERVATIONS`

All returned values retain source model, period, baseline and location metadata.
CSV export contains annual values. The JSON endpoint additionally exposes
monthly, seasonal and extreme-index rows.
