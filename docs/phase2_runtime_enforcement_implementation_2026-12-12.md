# Phase 2.1 — Runtime enforcement of the scientific formula policy

**Date:** 2026-12-12  
**Base:** `main`  
**Branch:** `feature/physics-runtime-safety-2026-12-12`  
**Purpose:** Turn the Phase-2 formula registry from a documentation-only classification into a fail-closed runtime gate for the identified high-level legacy reconstruction paths.

## Executive result

The Phase-2 audit found that the registry's `execution_policy` field was descriptive only. This branch adds `uzpac/science/formula_policy.py` and inserts checks into the listed reconstruction, calibration, hydrology/agro, GHG, ML and standalone legacy forecast entry points.

A scientific reconstruction is permitted only when **both** conditions are explicitly present in `data/formula_registry.json`:

- `status == "SCIENTIFICALLY_VERIFIED"`
- `execution_policy == "ALLOW_FOR_SCIENTIFIC_RECONSTRUCTION"`

No current formula record meets this standard. Therefore, the affected legacy entry points now stop before reading data or producing a scientific-looking output. Unknown formula IDs and missing/corrupt registries also fail closed.

This is a safety correction, not a substitute for calibration. It intentionally prevents unsupported calculations from being presented as validated results while the evidence-backed replacements are developed.

## Runtime gate coverage

### High-level Python entry points

- `paleo_master_cli.run_master_analysis`
- `paleo_query.run_query`
- `paleo_feels_like_system.run_feels_like_query`
- `paleo_agro_system.run_agro_paleo`
- `multi_proxy_paleo_engine.run_multiproxy`
- `seasonal_paleo.run_seasonal_paleo`
- `ml_paleo_ensemble.run_ml_reconstruction`
- `core_calibration_220.run_220_calibration`
- `build_and_calibrate_220.run_full_220`
- `calibrate_and_export.load_and_fit`
- `ghg_primap_module.apply_ghg_to_220_sites`
- `ghg_multi_gas_model.fit_multigas_model`
- `integrate_all_external_sources.evaluate_crops`
- `agro_ghg_220.run_agro_ghg_220`

### Legacy standalone scripts

- `reconstruct_historical_era.py`
- `site_paleo_analyzer.py`
- `uz_paleo_forecast.py`
- `multi_step_forecast.py`
- `predict_baseline.py`
- `scenario_hist_forecast.py`
- `scenarios_baseline.py`
- `train_co2_ssp_model.py`
- `build_dual_ssp_dashboard.py`
- `build_final_dashboard.py`
- `build_holocene_composite.py`
- `calibrate_uzb_meteo.py`

Standalone scripts that previously executed calculations at import/startup now stop before the calculation block. This is intentional: they are command-line/report-generation scripts, not safe data-only import modules.

## Tests

Added `tests/test_formula_policy.py` to cover:

1. loading the existing 36+ record formula registry;
2. blocking unverified δ18O transfer;
3. blocking the artificial lake proxy;
4. blocking dimensionally invalid crop-water calculations;
5. blocking unknown formula IDs;
6. failing closed when the registry is missing;
7. allowing only an explicitly approved test record;
8. checking that the named high-level entry points contain the gate;
9. checking that the named standalone scripts are gated before calculation.

The existing GitHub Actions `scientific-validation` workflow runs unittest discovery and compiles the `uzpac` package. The new tests are included by unittest discovery. A workflow result must be checked after this branch is pushed/opened as a PR; no local test result is claimed here.

## What was deliberately not changed

- No proxy measurements, chronology files, climate caches, archaeological data or results were edited.
- No coefficient was replaced by a guessed value.
- No synthetic data was introduced as calibration evidence.
- No formula is labelled scientifically verified.
- No merge to `main` and no Render deployment were performed.

## Remaining work — not falsely marked complete

The runtime gate covers the named high-level paths, not every low-level helper or every script in this large legacy repository. Additional formula-bearing modules must be brought under the same policy before release. In particular, future work must inspect all UI/API call paths and direct helper consumers, and add tests proving no unguarded public route can invoke blocked formulas.

The actual scientific replacements still require:

- source-specific Kesang and Tonnel'naya proxy-system interpretation and chronology-aware calibration;
- verified, seasonally matched instrumental targets;
- independent chronological and spatial holdouts;
- a catchment-aware water balance and dimensionally consistent irrigation conversion;
- a validated ET0 method with all required meteorological inputs;
- tree-ring chronology metadata, detrending/crossdating review and site/species/season calibration;
- a documented carbon-cycle and climate-response model for emissions scenarios;
- propagated chronology, measurement, calibration and structural uncertainty.

Until these are supplied and independently tested, the platform's affected reconstruction entry points remain blocked. The correct next step is not to invent coefficients; it is to assemble the missing source-specific calibration datasets and implement the evidence-backed replacement models behind the same registry gate.
