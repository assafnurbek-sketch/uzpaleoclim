# UzPaC Case 2 — integrated evidence, calibration and validation package

**Date:** 2026-12-13  
**Branch:** `case2/integrated-validation-2026-12-13`  
**Base:** `main@170d8b6869f6501c4e46a0c3da2a937550cf78fa`  
**Merge policy:** PR only; no merge to `main` performed.

## Purpose

This branch consolidates the seven requested Case 2 stages into one reproducible command and one GitHub Actions artifact. It reuses the repository's existing Phase 3, 4, 6 and 7 scientific modules instead of creating parallel implementations.

Run locally:

```bash
python scripts/run_case2_pipeline.py --output-dir ./artifacts/uzpac-case2
```

The `case2-integrated-validation` workflow runs the same command and uploads the complete result as `uzpac-case2-integrated-validation`.

## Stage-by-stage implementation

### 1. ERA5 and instrumental data provenance

- Acquires daily ERA5 inputs for Axsikent, Qanqa, Kesang Cave and Tonnel'naya Cave from the Open-Meteo Historical Weather API.
- Queries NOAA GHCN-Daily station metadata and element inventories within 300 km of Axsikent and Qanqa; downloads the nearest eligible daily station files, retaining raw values and all measurement/quality/source flags.
- Stores requested coordinates, returned grid coordinates, DEM elevation, model, variables, units, date coverage, request parameters, retrieval timestamp and SHA-256 manifest in the artifact.
- Keeps ERA5 classified as gridded model reanalysis, not a weather-station observation or cave microclimate.
- Legacy ERA5 caches and annual CSVs are not relabelled or overwritten.

Official product reference: https://open-meteo.com/en/docs/historical-weather-api
NOAA GHCN-Daily reference: https://www.ncei.noaa.gov/products/land-based-station/global-historical-climatology-network-daily (DOI: 10.7289/V5D21VHZ)

### 2. Speleothem and tree-ring source matching

**Speleothems**

- Preserves NOAA study 21350 source files and their existing source-value audit.
- Adds the SISAL_monv1 v8.2 site metadata file (75 cave sites) with CC BY 4.0 attribution and a source sidecar.
- Adds a reproducible name/coordinate cross-match for the repository's Kesang and Tonnel'naya cave archives.
- The cross-match finds no exact-name match and no coordinate match within 5 km for either cave. The nearest listed SISAL_monv1 site is Dharamjali Cave: 1,489.929 km from Kesang and 1,548.482 km from Tonnel'naya. A nearest neighbour at these distances is not a monitoring match.
- Consequently SISAL_monv1 cannot currently supply site-matched monitoring data for these specimens. The required raw precipitation isotope, drip-water isotope, drip rate, modern carbonate and cave logger series still need direct archive/sample matching or acquisition from the original data holders.

Database DOI: https://doi.org/10.5158/ARP/29W5J3  
Data paper: https://doi.org/10.5194/essd-18-8667-2026  
NOAA archive: https://www.ncei.noaa.gov/access/paleo-search/study/21350  
Primary speleothem study: https://doi.org/10.1038/srep36975

**Tree rings**

- Uses the existing NOAA raw RWL KYRG012–KYRG015 experiment.
- Separately downloads and calibrates the PAGES2k v2.0.0 Kyrgyz standardized growth-index records; raw RWL and published trsgi remain separate source families.
- Fits detrending/scaling and climate response only on the calibration period; holds out later years chronologically.
- Conflicting elevation metadata is not silently reconciled and no unsupported altitude correction is applied.

### 3. Proxy-specific calibration

- Tree-ring raw RWL and PAGES2k series are calibrated separately against documented ERA5/ERA5-Land seasonal targets.
- Candidate target windows are constrained by source seasonality metadata.
- The workflow records coefficients and validation metrics as experimental artifact outputs only.
- No speleothem transfer function is fitted: no matching monitoring series exists for the actual cave archives.
- ERA5 cannot substitute for measured precipitation/drip-water isotopes or modern carbonate.

### 4. Chronological uncertainty

- Runs the existing Phase 6 audit for all registered δ18O/δ13C source series.
- Retains only explicitly reported marginal 2σ intervals with unique exact-depth links.
- Does not infer Gaussian probability, interpolate missing age errors, or invent a cross-depth covariance matrix.
- A coherent Monte Carlo age-depth ensemble and Bayesian hierarchical fit remain blocked until the source chronology model/covariance and proxy-specific calibration evidence are available.

### 5. Independent back-test and baselines

- Runs chronological expanding-window blocked validation, multi-block tests, LOSO/LOPO where estimable, autocorrelation-aware surrogate significance and FDR correction.
- Reports climatology and persistence baselines with RE/CE and error metrics.
- Short instrumental/reanalysis overlap is not represented as validation of a millennial transfer function.
- A test or a positive metric does not promote a model to scientifically validated.

### 6. Monument and oasis comparison

- Produces a metadata-only inventory of site and region classification status.
- The climate reconstruction comparison remains blocked because there are zero scientifically validated production proxy models.
- Site candidate-region IDs and geographic bounding boxes are not treated as confirmed historical-geographic assignments.
- The existing `compare_sites.py` paleoclimate output is not run by this pipeline, preventing unvalidated formula outputs from being republished as scientific results.

### 7. Pseudoproxy experiments

- Runs the existing deterministic 54-scenario synthetic benchmark.
- Labels all generated values `SYNTHETIC/MODELLED`.
- Treats the benchmark as a software/method stress test only; it is not empirical validation of Central Asian paleoclimate.

## Expected outputs

The workflow artifact includes:

- daily ERA5 site data and SHA-256 provenance manifest;
- raw-RWL and PAGES2k calibration reports, annual chronologies, climate targets and source manifests;
- independent back-test JSON and summary CSV;
- Phase 6 chronology uncertainty JSON/Markdown;
- SISAL_monv1 cave identity cross-match report;
- Phase 7 pseudoproxy scenario outputs;
- consolidated `case2_integrated_report.json` and `case2_integrated_report.md`.

## Scientific decision at the time of implementation

The repository already contains reproducible experimental methods for tree-ring calibration, independent back-testing, conservative chronology uncertainty accounting and controlled pseudoproxy testing. This branch joins those components and adds a direct SISAL monitoring-site identity audit.

The following claims remain explicitly unsupported:

1. A validated modern speleothem δ18O or δ13C transfer function for KS06A/KS08 or TON1/TON2.
2. A full chronology ensemble from the NOAA exports without cross-depth age covariance/age-model information.
3. A validated millennial tree-ring transfer function from a short instrumental overlap.
4. A scientifically valid Axsikent–Qanqa climate comparison based only on candidate regional labels and current proxy inventory.

**Production scientific calibration count remains zero unless new, source-backed evidence and independent review justify a specific model.** The pipeline can finish successfully while reporting these scientific blockers; that is the intended fail-closed behaviour.

## Preservation and review

- No original proxy source file is modified.
- No legacy result CSV/HTML is overwritten.
- No production coefficient or formula status is promoted.
- No synthetic observation is mixed into empirical calibration.
- No PR is merged by this workflow.
