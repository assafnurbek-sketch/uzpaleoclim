# UzPaC scientific foundation audit — consolidated status

Date: 2026-12-12  
Base branch: `main`  
Working branch: `work/scientific-foundation-registry`

## Scope and evidence policy

This branch establishes the 15-workstream evidence registry and removes several unsafe calculation fallbacks. It does **not** certify the platform as scientifically validated. A calculation is blocked when a required input is missing, unverified, or outside its documented coverage. No gap filling is enabled in this phase.

## Implemented in this branch

- M01 — Site registry: the 220-site registry has an explicit `geo_unit` field, JSON Schema and non-destructive audit script. Region, geo-unit and period gaps and duplicate names are reported, not inferred or auto-merged; record-level archaeological review remains open.
- M02 — Instrumental baseline: seasonal daily climate now uses the Open-Meteo Archive API with explicit ERA5-Land model selection, source/coordinate metadata and SHA-256 cache validation. The master baseline rejects unverified legacy caches and numeric defaults.
- M03 — Proxy data: the registry defines required metadata and chronology evidence. Source-by-source chronology, units and age-model audit remains open.
- M04 — Proxy-system/multi-proxy reconstruction: registered as a required workstream; physical proxy-system calibration and independent validation remain open.
- M05 — ML: synthetic training targets and fallback coordinates were removed. Training requires real proxy inputs and a minimum calibration sample; reported metrics use a chronological holdout rather than training-set fit.
- M06 — Seasonal reconstruction: synthetic monthly midpoint generator removed; source-verified ERA5-Land daily inputs are required. The baseline requires at least 25 valid years per season in 1951–1980.
- M07 — Solar/volcanic forcing: NOAA solar TSI parser now reads named `age_calBP` and `TSI` columns. Natural-forcing requests outside the table coverage are blocked.
- M08 — Hydrology: synthetic GloFAS payload and 45 m³/s default removed. A cache is accepted only with source, units, coordinates and valid non-negative discharge values in a provenance sidecar.
- M09 — Soil: regional hardcoded soil defaults and unverified legacy caches are rejected. SoilGrids outputs are classified as `MODELLED`, not `OBSERVED`.
- M10 — Agroecology: agro-climate synthetic generator removed; old unverified caches and out-of-range proxy interpolation are blocked. The yield/suitability distinction and unit harmonization still need full validation.
- M11 — GHG/SSP: arbitrary CO2 concentration sequence removed from `add_ghg_ratio.py`; sourced concentration records and citations are required. The dual SSP dashboard now requires cited CO2 and SSP input files and blocks extrapolation beyond CO2 coverage.
- M12 — Spatial/environmental context: registry requirements are defined; catchment, terrain and environmental-layer matching remain open.
- M13 — Uncertainty: ML chronological holdout metrics added. Proxy chronology uncertainty, ensemble calibration, interval coverage and propagated uncertainty remain open.
- M14 — Provenance: seasonal and soil/hydrology paths now reject unverified inputs; cache checksums and source metadata are used in seasonal ERA5-Land. End-to-end run manifests and instrumentation across every endpoint remain open.
- M15 — API/security/release: a focused GitHub Actions validation workflow and regression tests were added. API route validation, download-path hardening, integration coverage and release/deployment verification remain open.

## Regression and CI status

The following regression cases have been added:
- empty and out-of-range proxy interpolation;
- natural-forcing coverage boundary;
- no synthetic ML training fallback;
- missing GloFAS source cache;
- unverified legacy soil cache rejection;
- missing or unverified seasonal daily cache rejection.

The first CI attempt failed during whole-repository compilation because several pre-existing, untouched files contain Python 3.11 syntax errors (including `fix_river_snap.py` and multiple f-strings). The workflow was narrowed to the audited modules and tests. The focused GitHub Actions run completed successfully for the initial fail-closed regression suite. After that run, the 220-site validator and its three additional tests were added; a new CI result for those latest additions has not yet been returned. This does not certify the entire repository or the scientific validity of all model outputs.

## Critical remaining blockers before data-gap filling

1. Run and fix the focused CI suite to green.
2. Complete chronology/unit/source audit for every proxy input and verify NOAA/Guliya age conventions.
3. Validate ERA5/ERA5-Land cache lineage for all existing master/agro caches; do not infer source from filenames.
4. Implement catchment-aware GloFAS matching and regional discharge validation; the present change intentionally blocks unverified caches rather than fabricating a flow.
5. Replace the prototype natural-forcing table with cited, versioned forcing datasets and uncertainty.
6. Validate crop water-balance units and keep suitability scores separate from yield estimates.
7. Validate CO2 concentration, emissions and radiative forcing as separate quantities; connect scenario inputs to versioned SSP data.
8. Complete site-registry duplicate resolution, geographic unit classification, period evidence and per-site provenance.
9. Complete independent validation (rolling-origin, leave-one-site-out, leave-one-proxy-out, pseudoproxy experiments) and uncertainty coverage.
10. Complete API security, integration tests, run-manifest coverage and release checks.

## Release rule

No merge to `main`, no Render deployment, and no data-gap filling are authorized by this branch. Existing legacy caches are not deleted; where their lineage cannot be proven, calculation is blocked until they are refreshed from an authoritative source.
