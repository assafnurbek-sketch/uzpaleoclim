# UzPaC Development Roadmap

The order reflects dependencies: source reliability first, scientific validation second, expanded archaeological and archaeobotanical evidence third, and publication / deployment last.

## Phase 0 — Stability and basic quality gates

- [x] Repair served web app JavaScript syntax errors and initialise analysis view state.
- [x] Repair the standalone frontend copy's broken sources-view script and state.
- [x] Fix sidebar URL path comparison and add site registry JSON route.
- [x] Escape user feedback before rendering.
- [x] Restrict downloads to files inside the results directory.
- [x] Use a threaded HTTP server.
- [x] Enforce six-feature ML input validation and reject synthetic calibration targets.
- [x] Replace in-sample ML error with an initial chronological holdout metric.
- [x] Block ML and seasonal reconstruction when proxy/forcing coverage is absent; remove endpoint-hold and zero-value predictor substitutions.
- [x] Reject legacy climate caches without provenance metadata.
- [x] Remove synthetic monthly seasonal baseline substitution.
- [x] Remove synthetic river discharge default.
- [x] Remove import-time mutation of integrated proxy cache.
- [x] Add unit tests, JavaScript syntax checks and CI workflow.
- [ ] Execute CI successfully and resolve any test failures.
- [ ] Verify runtime API paths on the deployed host.

## Phase 1 — Data architecture and governance

- [ ] Create immutable RAW / PROCESSED / ANALYSIS_READY / RESULTS layers; current registry and schemas are foundations, not yet a full storage migration.
- [ ] Introduce dataset/source IDs, checksums, licences, access dates and versioned manifests.
- [ ] Complete source citation, age unit, time scale, proxy unit and parser review for each cave / ice / solar / tree-ring file.
- [ ] Fill site-region values only from verified gazetteers or archaeological publications.
- [ ] Review repeated site names while retaining unique site IDs.
- [ ] Add archaeological contexts, chronology and sample tables.
- [ ] Add archaeobotanical seed / fruit / charcoal / phytolith / starch / pollen schemas.
- [ ] Link Axsikent and Qanqa finds to excavation context, recovery method, sample volume and dating.
- [ ] Add dataset cards and data dictionary.
- [ ] Version external datasets and derived results with DVC or an equivalent manifest system.

## Phase 2 — Climate and proxy data quality

- [ ] Replace heuristic age parsing with source-specific parsers.
- [ ] Preserve raw age, source age unit, converted BP age, CE year and age uncertainty.
- [ ] Preserve raw isotope values; document centring, normalisation and chronology treatment.
- [ ] Validate daily climate archive response and annual coverage by year.
- [ ] Record the upstream model/product identifier.
- [ ] Validate hydrology variables, units, dates, basin and river-cell semantics.
- [ ] Distinguish observed river-gauge data from modelled GloFAS / Flood API values.
- [ ] Mark soil profile source and method in every UI output.
- [ ] Regenerate and validate anomaly output; do not use previously empty anomaly stages.

## Phase 3 — Scientific ML and reconstruction

- [x] Validate six-feature scaler dimensions.
- [x] Reject pseudo-labelled fallback calibration.
- [x] Add chronological holdout validation.
- [x] Mark out-of-calibration reconstruction years.
- [ ] Add blocked temporal cross-validation.
- [ ] Add spatial / leave-one-site-out validation.
- [ ] Add independent proxy validation.
- [ ] Benchmark against linear, ridge, GAM and tested sklearn models.
- [ ] Calibrate predictive intervals and propagate chronology / analytical errors.
- [ ] Evaluate source ablation and proxy dependence.
- [ ] Add model cards and run manifests.
- [ ] Match output temporal resolution to proxy resolution.

## Phase 4 — Archaeology, archaeobotany and agroecology

- [ ] Add archaeological context and sample register.
- [ ] Add taxon-level archaeobotanical data for seeds, fruits and crops.
- [ ] Add wood charcoal / anthracology and fuel-use evidence.
- [ ] Add phytolith, starch grain and pollen datasets with lab methods and confidence.
- [ ] Add archaeozoological and stable-isotope modules only when supported by real sample records.
- [ ] Use crop-specific ecological ranges and seasonal water balance.
- [ ] Compare reconstructed agroecological suitability with excavated crop evidence without treating model scores as proof of cultivation.
- [ ] Build site-specific evidence reports for Axsikent, Qanqa, Quva, Mug'tepa and other verified sites.

## Phase 5 — Platform engineering and publication

- [ ] Separate backend API, static frontend, scientific computation and data ingestion.
- [ ] Establish supported deployment server and environment lockfile.
- [ ] Add structured logs, request validation, timeouts, rate limits and error reporting.
- [ ] Add role-based editing and review before accepting public data uploads.
- [ ] Add automated release checks, versioned dataset releases and archival DOI workflow.
- [ ] Create reproducible notebooks and documentation for every published result.
- [ ] Publish transparent limitations, model cards and dataset cards.

## Definition of done

A module is complete only when its source data are traceable; units and chronology are explicit; code is tested; output carries provenance and uncertainty; validation is reported; and results can be regenerated from a versioned configuration.
