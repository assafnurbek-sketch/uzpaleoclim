# ERA5 pilot: 021–025

Scope: Baraktom qal’asi, Beshqo‘rg‘ontepa, Bobo-tepa, Bolaliktepa, Bo‘ztepa. Each previously had zero grid days in the 40-task daily snapshot. Exactly 27,759 expected UTC dates per site (1950–2025). The canonical site ID and coordinates are read without modification.

The pilot uses explicitly requested ERA5 via Open-Meteo's historical archive, not ERA5-Land or weather-station observations. No unlabelled fallback. Copernicus CDS acquisition requires a separately configured account and is not exercised here. See https://open-meteo.com/en/docs/historical-weather-api. Requests are individual locations in 10-year windows (the final window is six years), with bounded retries, no simultaneous requests on the primary runner, raw response cache and SHA-256. A successful response is not proof every variable has data: nulls remain null. Soil temperature/moisture refer to the 0–7 cm layer; pressure is surface pressure, snow depth is in metres. API grid coordinates/elevation are not surveyed coordinates.

Run from repository root:
    python -m unittest discover -s tests -p test_era5_recovery_pilot.py
    python -m scripts.era5_recovery_pilot --output era5-pilot
    python -m scripts.era5_recovery_noaa --output era5-pilot

The pilot checks exact calendar dates, units, finite numeric values, nonnegative precipitation/wind/radiation/snow, temperature ordering, humidity/soil moisture bounds and stable grid metadata. It records counts for each of 12 variables. Core complete means TMAX/TMIN/PRCP cover all dates; complete_all is a separate criterion. A null snow-depth response is not treated as zero. No transfer or agroclimate formulas enabled.

NOAA comparisons reuse the assigned station IDs from reports/research/daily.csv, download each station once and apply existing GHCN quality rules (including OBS_TIME audit). Bias = ERA5 minus station; MAE/RMSE/r and paired days are computed on matching nominal dates. ERA5 UTC vs local NOAA observation windows, height, station representativeness and reanalysis assimilation constrain interpretation. ET0 and ancient climate are not validated.

The GitHub workflow uploads independently reproducible raw response files, per-request metadata, five compressed daily CSVs, SHA-256 and per-variable counts in manifest.json, NOAA station source files and comparison JSON. Its final gate requires all five sites' complete core data and nonzero pairs for each selected element; 12-variable completeness remains a separate reported flag. No production data/Render changes.
