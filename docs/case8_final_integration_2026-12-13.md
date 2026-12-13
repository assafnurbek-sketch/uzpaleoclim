# UzPaC Case 8 — final integration and merge-readiness

**Date:** 2026-12-13  
**Repository:** assafnurbek-sketch/uzpaleoclim  
**Base:** main after Case 7 PR #42  
**Branch:** case8/final-integration-2026-12-13  
**Purpose:** integrate the accepted Case 1–7 software/evidence foundations into one reproducible pre-merge report without claiming scientific release readiness.

## 1. Scope

Case 8 is the final integration and merge-preparation layer. It does not repeat the earlier repository audit or re-open accepted scientific decisions. It consolidates the current source-of-truth registries, calculation-mode safety policy, provenance foundations, validation workflow, regional-comparison evidence and archaeological evidence boundary.

The integration runner is read-only with respect to project inputs. It:
- verifies that the expected integration components and reports are present;
- reconciles the 48-entry formula registry with its accepted Case 7 baseline;
- checks that no formula has silently become scientifically approved;
- confirms the calibration registry still reports zero scientifically calibrated models;
- checks the dataset registry and the two registered regional comparison units;
- checks that calculation execution remains disconnected and browser-supplied input verification is rejected;
- records SHA-256 hashes for the integration contracts and evidence documents;
- writes a JSON manifest and Markdown report to a caller-supplied output directory.

## 2. What is integrated

| Area | Integrated source of truth | Case 8 treatment |
|---|---|---|
| Formula governance | data/formula_registry.json | 48 records and scientific permissions checked; no formula promoted |
| Dataset/proxy inventory | data/dataset_registry.json | Registry presence and record count captured |
| Calibration evidence | data/calibration_registry.json | Exploratory work distinguished from scientific approval; approved model count remains 0 |
| Calculation modes | uzpac/science/calculation_modes.py, uzpac/api/calculation_readiness.py | Fail-closed readiness only; no proxy-to-climate execution |
| ML and independent validation | uzpac/science/ml_benchmark.py, uzpac/science/independent_backtest.py | Existing test/benchmark infrastructure inventoried; not represented as a validated ancient-climate model |
| Chronology uncertainty | uzpac/science/chronology_uncertainty.py | Existing uncertainty foundation inventoried |
| Runtime provenance | provenance_runtime.py and A1–A9 implementation record | Recognised as partial, not yet one complete manifest for every API request/adapter/cache |
| Regional comparison | data/oasis_comparison_registry.json | Fergana Valley and Tashkent Oasis remain evidence-inventory units, not ranked or quantitatively compared |
| Archaeological evidence | Phase 8 archaeological evidence inventory and sample schema | Missing Axsikent/Qanqa sample-level observations remain missing; no finds are inferred |
| Automated validation | .github/workflows/scientific-validation.yml | Existing full unit/regression, audit, calibration/back-test, pseudoproxy and artifact steps retained; Case 8 report added |

## 3. Scientific and data safeguards

The following decisions are preserved:
- All 48 formula IDs, expressions, findings, coefficients, execution policies and source datasets remain unchanged by Case 8.
- No formula or model is newly marked SCIENTIFICALLY_VERIFIED.
- The current calibration registry remains at scientifically_calibrated_models = 0.
- Data-analysis mode remains descriptive/diagnostic; exploratory reconstruction remains explicitly labelled and is not executed through the readiness endpoint; scientific reconstruction remains blocked.
- Unknown source, chronology, units, coverage and uncertainty are not replaced with guessed values.
- The two regional comparison units do not acquire inferred historical polygons, site memberships or common time windows.
- Axsikent and Qanqa do not acquire invented archaeobotanical sample records. The Phase 8 inventory explicitly records the absence of such sample-level data in the repository inventory.
- Existing raw datasets, caches, results and reports are not deleted or overwritten.

## 4. Reproducibility output

Run the integration report with:

    python scripts/run_case8_final_integration.py --output-dir /tmp/uzpac-case8-final-integration

The runner writes:
- case8_integration_manifest.json — repository commit/branch metadata, integration checks, declared limitations and SHA-256 source manifest;
- case8_integration_report.md — human-readable summary of the same evidence.

The workflow stores both as a GitHub Actions artifact. The manifest hashes the source contracts/documents used for the integration snapshot. It is not a claim that every runtime request already emits one complete end-to-end provenance manifest.

## 5. Acceptance and merge decision

Case 8 can be considered software-integration-ready for review only when:
1. the integration runner exits successfully;
2. the full repository unit/regression suite passes;
3. existing source, chronology, formula, calibration, regional and pseudoproxy validation steps pass;
4. the Case 8 JSON/Markdown artifact is uploaded successfully;
5. the PR diff contains only the integration runner, its tests, this report and the CI wiring.

A passing software pipeline is not scientific validation.

## 6. Explicit blockers outside this merge

The following are not silently marked complete:
- no scientifically calibrated paleoclimate model is currently approved;
- archive- and season-specific proxy calibration and independent evidence review remain incomplete for several proxy families;
- regional historical boundaries, site membership and common comparison periods remain unresolved;
- Axsikent/Qanqa archaeobotanical sample-level evidence is not present in the repository inventory;
- runtime provenance aggregation across every API request, external adapter, comparison and cache remains partial;
- deployment smoke testing, production security controls and release verification are not performed by this PR.

Therefore the correct status is **software integration prepared for review; scientific release and deployment remain blocked/pending**.

## 7. Non-actions

- No merge to main is performed by this work.
- No Render deployment is performed.
- No scientific coefficient, formula status, proxy value, chronology or source dataset is changed.
- No existing result or source file is removed.
