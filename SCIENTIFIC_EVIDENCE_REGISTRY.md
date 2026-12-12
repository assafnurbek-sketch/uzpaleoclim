# UzPaC Scientific Evidence & Methodology Registry

Status: foundational specification; not a claim that methods are already implemented or validated.
Scope: paleoclimate, ML, seasonal reconstruction, forcing, hydrology, soil, agroecology, GHG/SSP, archaeological sites, provenance, API and release validation.
Policy: this registry does not fill missing data. Gap detection and gap filling are a later, separate phase.

## 1. Governing scientific rules

Every result must be traceable to exact input datasets, versions, sources, units, calendars, chronology, spatial reference, transformations, method, parameters, code commit, validation design and uncertainty. Missing or incompatible required evidence must block the calculation or produce a clearly qualified result. No silent defaults, synthetic calibration targets, edge-value extrapolation, zero-filling or fabricated observations are permitted.

An 85% threshold is not a universal scientific accuracy metric. Each module must use domain-appropriate validation statistics. Any internal quality grade is a governance score, not a probability that a reconstruction is correct.

## 2. Controlled evidence classes

| Class | Meaning |
|---|---|
| OBSERVED | Instrumental or directly measured observation |
| PROXY | Measured archive proxy; not a direct climate variable |
| EXTERNAL_DATA | Retrieved value from a named external dataset |
| DERIVED | Deterministic transformation of traceable inputs |
| RECONSTRUCTED | Inference from proxy/model evidence |
| MODELLED | Process or statistical model estimate |
| SCENARIO | Conditional scenario output, not a forecast |
| IMPUTED | Statistical missing-value estimate; separately evaluated |
| SYNTHETIC_TEST | Artificial test data; never scientific calibration |
| UNAVAILABLE | Required evidence absent; preserve missingness |
| UNKNOWN | Origin or semantics cannot be established |

Legacy data without sufficient metadata remain UNKNOWN.

## 3. Mandatory dataset metadata

Each dataset record must include: stable dataset_id; title; provider/authors; source URL and DOI/identifier; exact version; retrieval timestamp; licence; file/resource path; SHA-256; variable and units; conversion; calendar and age convention; temporal and spatial coverage; native resolution; CRS; measurement/model method; quality flags; known limitations; evidence class; permitted uses; citation; review status and reviewer.

Each method record must include: method_id; module; version; scientific rationale and references; required inputs and compatibility constraints; equations/parameters with units; calibration interval; independent validation design; output variables/units; uncertainty method; failure modes; acceptance tests; implementation status.

Each run manifest must link run_id, site_id, requested interval, dataset and method IDs, source versions/checksums, chronology version, code commit, parameter set, environment, transformations, calibration/validation periods, uncertainty summary, provenance events and output hashes.

## 4. Module register — 15 workstreams

### M01 — Archaeological site and regional registry
Maintain immutable site IDs, canonical/alternative names, coordinates and coordinate uncertainty, source, country, region/oasis, archaeological period bounds, dating source/method and review state. Never merge repeated names automatically. Candidate region rectangles are screening aids, not proof. Validate unique IDs, coordinate ranges, region references, duplicate-name review and sourced chronology. Current audit: the bilingual region catalogue exists, but the separate master_220_sites.json still contains empty region and period fields; reconcile by stable IDs, never name-only matching.

### M02 — Instrumental climate baseline (ERA5/ERA5-Land)
Use versioned Copernicus ERA5 and ERA5-Land plus quality-controlled station observations where available. ERA5-Land is a land-model replay forced by ERA5 atmospheric fields, not independent confirmation of ERA5. Record grid cell, elevation, variable accumulation convention, timezone, daily/monthly/annual aggregation and missing-day counts. A monthly midpoint sequence is not daily data. Validate against independent stations using bias, MAE, RMSE, correlation and seasonal diagnostics. Reanalysis is a modern baseline, not direct evidence for antiquity.

### M03 — Proxy data and chronology
Register each speleothem, tree-ring, ice-core, lake-sediment, pollen and charcoal series independently. Preserve raw and processed data, archive location, age/depth convention, units, analytical uncertainty, chronology model and temporal resolution. Never infer age units from numeric magnitude. Keep CE, cal yr BP and radiocarbon yr BP distinct. Propagate age uncertainty. Validate against source publications, chronology monotonicity, overlap and leave-one-record-out tests.

### M04 — Proxy System Models and multi-proxy reconstruction
Prefer archive-specific Proxy System Models or justified transfer functions over universal isotope-to-temperature coefficients. Model the forward process and relevant archive seasonality, moisture source, elevation, cave temperature, kinetic effects and biological response where supported. Distance-only inverse-power weights require justification and sensitivity tests. Validate with pseudoproxy experiments, withheld proxies/sites and independent reconstructions.

### M05 — ML reconstruction
Compare regularized linear baselines, Random Forest, Gradient Boosting, Gaussian Process and Bayesian hierarchical methods. Similar algorithms trained on identical features are not independent evidence. Enforce a fixed feature schema; prohibit silent truncation, zero-fill and synthetic targets. Use chronological holdout, rolling-origin, leave-one-site-out, leave-one-proxy-out and pseudoproxy tests. Report MAE, RMSE, bias, R², RE/CE where appropriate, baseline skill and interval coverage. Fit preprocessing on training data only. GPR posterior SD is not total reconstruction uncertainty; do not apply uncalibrated multipliers.

### M06 — Seasonal reconstruction
Require seasonally resolved instrumental baselines and proxies with defensible seasonal sensitivity. Do not distribute annual anomalies among seasons using hand-written coefficients unless independently calibrated. Distinguish seasonal means, daily extrema and extreme indices. A few monthly midpoint values are not daily data. Validate seasonally against stations and blocked temporal tests; if seasonality is unsupported, block seasonal output.

### M07 — Solar and volcanic forcing
Use named, versioned solar and volcanic series with source-specific chronology and physical units. Parse named columns, never numeric-column heuristics. Do not repeat final forcing values beyond coverage. Distinguish forcing from climate response. Test source fixtures, units, chronology, overlap and parameter sensitivity. eVolv2k, NASA GISS/Sato-Lacis and GloSSAC are candidates, not ingested evidence until harmonized.

### M08 — Hydrology and river discharge
Use GloFAS, GRDC gauges, national hydrometric data and HydroSHEDS/HydroRIVERS network context. Match the grid cell to the actual river and upstream catchment. Runoff depth is not discharge; a grid-cell estimate is not automatically site river flow. Preserve m³/s, runoff depth and catchment area separately. No artificial minimum flow or fixed default. Validate matched gauges with KGE/KGESS, NSE, bias, correlation and separate low-flow/seasonal diagnostics. Global skill does not certify local Central Asian basins.

### M09 — Soil properties
Use versioned SoilGrids predictions alongside local measured profiles/laboratory data. SoilGrids is a spatial prediction, not a site measurement. Preserve depth, units, prediction quantiles and uncertainty. Label fallbacks honestly; regional typical-soil values are not SoilGrids. Validate property-wise against local profiles and report bias/RMSE/interval coverage. Do not project modern soil directly into antiquity without a palaeopedological model.

### M10 — Agroecology
Separate CropSuitabilityIndex from PotentialYield. A suitability score is not yield in mass/area units. Use FAO-56 Penman–Monteith reference ET and crop coefficients only when input variables support them; maintain unit-consistent water balance, crop phenology, growing-degree days, salinity and irrigation constraints. Validate modern models against independent agronomic observations. Archaeobotanical finds are independent archaeological evidence, not climate calibration targets by default.

### M11 — GHG, concentration, forcing and SSP
Use versioned emissions inventories such as PRIMAP-hist, scenario pathways and a documented emulator such as FaIR; MAGICC may be a comparative model. Never interchange emissions (mass/time), concentration (ppm/ppb), radiative forcing (W/m²) and temperature response (°C). Preserve gas, sector, country/region, GWP basis, category, scenario and extrapolation flags. Check licences; PRIMAP-hist LULUCF needs special caution. Scenarios are conditional, not forecasts.

### M12 — Spatial/environmental context
Register elevation, slope/aspect, river network, basin boundaries, land cover and palaeogeography with source/resolution. Record CRS and transformations; quantify coordinate uncertainty. Straight-line distance does not establish hydrological connection. Validate geometry, CRS, scale, spatial cross-validation and coordinate sensitivity.

### M13 — Uncertainty and reliability
Report three dimensions separately: data reliability (source, metadata, measurement, chronology and coverage); model reliability (independent skill, transferability, baseline and structural sensitivity); traceability/reproducibility (manifest completeness, checksums and repeatability). Do not collapse these into an unexplained percentage. Missing independent validation blocks a high-confidence grade.

### M14 — Provenance and reproducibility
Record source reads, cache reads/writes, fallback attempts, missing sources, interpolation bounds, extrapolation, transformations and failures. Required manifest fields include dataset IDs/versions, DOI/URL, checksums, chronology, method/code version, parameters, calibration/validation, uncertainty and output hashes. An absent event does not prove an uninstrumented source was unused. Apply FAIR4RS-aligned software citation, version control, reviewable changes and pinned dependencies.

### M15 — API, security, integration and release
Validate inputs/output sizes; constrain file paths; use production WSGI/ASGI serving; avoid import-time data mutation; ensure helpers are defined before use; expose structured errors and provenance. Release gates: unit/integration/scientific-contract/security tests, frontend syntax, known-fixture end-to-end run, PDF/export check and deployment smoke test. Report code, test and deployment status separately.

## 5. Acceptance gates

A module is not scientifically validated unless all are true:
1. Inputs have registry records, source/version and units.
2. Requested temporal/spatial range is covered or the result is blocked/qualified.
3. Calendar, chronology and CRS are explicit.
4. No unlabelled synthetic/default/fallback enters scientific output.
5. Method and parameters have a published rationale.
6. Validation is independent of model fitting and has a suitable baseline.
7. Uncertainty is quantified and correctly interpreted.
8. Tests cover known failure modes.
9. Results are reproducible from the run manifest.
10. User-facing reports expose evidence class, limitations and validation period.

## 6. Implementation order before any gap filling

1. Freeze and inventory current main, branches, datasets, caches and CI.
2. Validate/version site, dataset and method registries.
3. Audit every active loader and calculation against this contract.
4. Correct unit, calendar, chronology, spatial matching and coverage errors.
5. Replace unsupported proxy coefficients with archive-specific PSM designs or disable the affected output.
6. Establish leakage-free ML and independent validation.
7. Correct seasonal, solar and volcanic forcing logic.
8. Validate hydrology and soil pathways with local comparisons.
9. Separate agroecological suitability from yield and archaeological inference.
10. Replace the GHG shortcut with a tested emissions-to-concentration/forcing model.
11. Propagate uncertainty and implement reliability gates.
12. Complete runtime provenance and reproducible manifests.
13. Harden API/security/deployment architecture.
14. Run full unit, integration, scientific-contract and end-to-end tests.
15. Only after these steps, design and implement Data Gap Detection & Scientific Gap Filling.

Until then, insufficient evidence must remain UNAVAILABLE or be reported as a qualified reconstruction. This document does not authorize synthetic gap filling.

## 7. Initial reference register

- ERA5-Land dataset: Copernicus C3S, DOI [10.24381/cds.e2161bac](https://doi.org/10.24381/cds.e2161bac); [ECMWF product page](https://www.ecmwf.int/en/forecasts/datasets/era5-land-hourly-data-1950-present).
- ERA5-Land description: Muñoz-Sabater et al. (2021), Earth System Science Data 13, 4349–4383, DOI [10.5194/essd-13-4349-2021](https://doi.org/10.5194/essd-13-4349-2021).
- Proxy System Models: Evans et al. (2013), Quaternary Science Reviews 76, 16–28, [publisher record](https://www.sciencedirect.com/science/article/pii/S0277379113002011).
- LiPD open data standard: [project](https://www.linkedpaleodata.org/) and [format specification](https://www.linkedpaleodata.org/format).
- GloFAS: Harrigan et al. (2020), Earth System Science Data 12, 2043–2060, DOI [10.5194/essd-12-2043-2020](https://doi.org/10.5194/essd-12-2043-2020).
- SoilGrids 2.0: Poggio et al. (2021), Soil 7, 217–240, DOI [10.5194/soil-7-217-2021](https://doi.org/10.5194/soil-7-217-2021).
- PRIMAP-hist: Gütschow et al. (2016), Earth System Science Data 8, 571–603, DOI [10.5194/essd-8-571-2016](https://doi.org/10.5194/essd-8-571-2016). Dataset v2.8 DOI [10.5281/zenodo.22876287](https://doi.org/10.5281/zenodo.22876287); verify exact release licence and LULUCF limitations.
- FaIR: Leach et al. (2021), Geoscientific Model Development 14, 3007–3036, DOI [10.5194/gmd-14-3007-2021](https://doi.org/10.5194/gmd-14-3007-2021).
- FAO-56: Allen et al. (1998), Crop Evapotranspiration, FAO Irrigation and Drainage Paper 56, [FAO reference](https://www.fao.org/4/X0490E/X0490E00.htm).
- FAIR4RS: Chue Hong et al. (2021), Research Data Alliance, DOI [10.15497/RDA00068](https://doi.org/10.15497/RDA00068).

This is an initial register, not proof that every local input has been reviewed. Each exact dataset release, source column, licence and regional applicability still requires verification.
