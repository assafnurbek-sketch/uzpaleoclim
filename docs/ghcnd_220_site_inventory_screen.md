# GHCN-Daily archive coverage screen — all 220 UzPaC sites

## Purpose

This workflow performs a first-pass NOAA GHCN-Daily station-inventory screen for every record in the canonical 220-site registry. It is designed to identify potential independent-observation sources before any site-level ERA5 validation is attempted.

## What it does

- Requires exactly 220 unique canonical site IDs and valid coordinates.
- Downloads the public NOAA GHCN-Daily station inventory.
- Finds stations within 250 km of each site.
- Reports the nearest station overall, the nearest station listed for each of TMAX, TMIN, and PRCP, and the nearest station whose inventory lists all three elements.
- Reports nominal inventory year ranges and their overlap with 1950–2025.
- Writes a per-site CSV, summary JSON, methodological report, and SHA-256 manifest.

## What it does not do

This is **not station validation** and must not be presented as such.

- Inventory first/last years do not prove that daily observations exist continuously between those years.
- It does not download daily station files, apply Q_FLAG/M_FLAG rules, calculate daily completeness, or assess homogeneity.
- It does not pair station records with ERA5 or calculate Bias, MAE, RMSE, or correlation.
- It does not validate any archaeological site's local climate.
- A nearest station may be climatically unrepresentative because of elevation, terrain, land cover, exposure, relocation, or observation-window differences.
- It does not validate ET0.
- Site coordinates, archaeological identities, and region classifications are inherited from the canonical registry and are not independently re-verified.

## Status interpretation

- `ARCHIVE_CANDIDATE_WITHIN_50KM`: at least one relevant element has inventory-year overlap and the nearest station is within 50 km.
- `ARCHIVE_CANDIDATE_50_100KM`: at least one relevant element has inventory-year overlap and the nearest station is 50–100 km away.
- `ARCHIVE_CANDIDATE_100_250KM`: at least one relevant element has inventory-year overlap and the nearest station is 100–250 km away.
- `NO_RELEVANT_ELEMENT_PERIOD_OVERLAP_1950_2025`: no listed TMAX/TMIN/PRCP element has inventory-year overlap with 1950–2025.
- `NO_GHCN_STATION_WITHIN_250KM`: no supported GHCN station is within the search radius.

These are archive-screen labels only. They are not validation grades or confidence scores.

## Next validation gate

A site can proceed to a full station/ERA5 comparison only after:
1. selecting a station with appropriate climate and elevation representativeness;
2. downloading the exact daily source file and preserving its checksum;
3. applying NOAA quality and measurement flags without filling missing values;
4. checking station history, observation windows, and daily coverage;
5. extracting ERA5 for the site's own verified coordinates and matching dates;
6. reporting element-specific sample size, coverage, Bias, MAE, RMSE, and correlation;
7. documenting limitations and keeping ET0 validation separate.

The four-station comparison in PR #130 is a separate first-pass case study. Its results are not transferred to the remaining sites.
