# UzPaC Master Remediation Register

**Date:** 2026-12-12  
**Repository:** `assafnurbek-sketch/uzpaleoclim`  
**Register branch:** `docs/master-remediation-register-2026-12-12`  
**Baseline:** `main` (repository inventory report identifies baseline `47e5abd56948cc9c65a6506f6532159627a4a094`)  
**Purpose:** consolidate prior audit findings and track verified remediation through code changes, tests, merge, and deployment.

## Status vocabulary

- **CONFIRMED IN AUDIT HISTORY** — recorded in a prior audit/report or PR description; not automatically revalidated against current `main`.
- **IMPLEMENTED ON BRANCH** — code exists on a feature branch; not integrated.
- **MERGED / DEPLOYED** — use only after current GitHub and Render evidence is checked.
- **OPEN** — remediation remains.
- **NOT VERIFIED** — evidence is insufficient. This is a result, not a separate audit task.

No source data or results may be fabricated. Preserve original source files. Files proposed for deletion must instead be preserved and their use reversibly disabled. Do not merge or deploy without an explicit user approval after review.

## A. Prior audit findings carried forward

| ID | Finding from prior audit history | Known code/data location | Prior proposed/implemented response | Current remediation status |
|---|---|---|---|---|
| A-01 | SoilGrids inverse-distance weighting (IDW) output lacked complete run-level provenance. | `soil_self_healing.py::get_soilgrids_profile`; caller wiring in `paleo_master_cli.py` / API | Commits `5cb14a4` (IDW provenance), `76268d1` (/api/run_all integration). Prior reports said static checks passed; runtime/API/browser validation was not done then. | Recheck current `main`, call chain, and runtime tests. |
| A-02 | Background soil/cache healing needed explicit provenance for success, missing source, and cache update outcomes. | `soil_self_healing.py::_background_heal`; cache outputs under `results/PROVENANCE_SOIL_HEAL_*.json` | Commits `8c108e0`, `4ab90a1`; static checks were reported. | Verify commit ancestry and runtime/API behavior. |
| A-03 | Cache reads needed provenance validation rather than trusting file presence. | `soil_self_healing.py::_load_cache` | Commits `e9b8db9`, `1039886`; earlier history says branch `feature/runtime-provenance-audit` was merged through `e6c3f61`. | Verify current `main` contains changes and run tests; do not rely on historical statement alone. |
| A-04 | ERA5 cache collection contained many empty or questionable records. An earlier inventory recorded 225 ERA5 caches, 219 header-only. | `paleo_master_cli.py::_pm_safe_era5_daily`, `paleo_master_cli.py::get_era5_full`; `data/era5_*` | PR #13 proposed deleting candidate files; a separate dependency audit mapped readers and proposed reversible quarantine. | Preserve files; revalidate current data and implement category-by-category deactivation only after reader checks. |
| A-05 | GloFAS-named files may contain non-discharge or unverified payloads; a historical audit reported suspicious River Q values and a low-flow floor. | `integrate_all_external_sources.py::get_glofas_baseline`; `fix_river_snap.py`; River Q consumers | Require real provenance/units and reject unverified caches; inspect `max(1.0, ...)` behavior rather than silently flooring real low flows. | Revalidate current code and files; tests required before change. |
| A-06 | Synthetic ERA5 / ML fallback paths could be mistaken for real climate observations. | `paleo_master_cli.py`, `ml_paleo_ensemble.py`, `integrate_all_external_sources.py`, `seasonal_paleo.py`, `multi_proxy_paleo_engine.py`, `paleo_feels_like_system.py`, `site_paleo_analyzer.py` | PR #2 and PR #13 describe fail-closed guards and removal of synthetic response generators on their branches. | Inspect exact current code and branch diffs; keep synthetic fixtures separate from scientific inputs. |
| A-07 | Proxy coverage gaps and edge-value extension / zero substitution risked invalid reconstruction inputs. | `paleo_master_cli.py`, `multi_proxy_paleo_engine.py`, `seasonal_paleo.py`, `ml_paleo_ensemble.py`, `site_paleo_analyzer.py`; `uzpac/science/shared_proxy_methods.py` | PR #14 adds strict interpolation and blocks missing proxies / unverified forcing. | PR #14 is open and depends on PR #13 branch; review and rebase/rebuild without importing prohibited deletions. |
| A-08 | ML evaluation previously relied on in-sample error and lacked robust simple baselines. | `ml_paleo_ensemble.py`; `uzpac/science/validation_baselines.py` | PR #15 adds climatology and rolling one-step persistence comparisons on a chronological holdout. | Open PR; review tests and integration after its P0 dependency is safely resolved. |
| A-09 | Tree-ring feature construction used a centred window that could include future observations. | `ml_paleo_ensemble.py::build_feature_vector` | PR #16 changes to a trailing window and adds leakage tests. | Open PR; review with PR #15 dependency and broader proxy leakage paths. |
| A-10 | The 220-site registry had missing region metadata and many zero-valued average-temperature fields; previous audit recorded 220 empty region fields and 201 `avg_T_C=0`. | `data/master_220_sites.json`; `site_paleo_analyzer.py` and registry consumers | Do not infer missing metadata or replace missing values with zero; add explicit missingness / source metadata. | Revalidate current registry; distinguish real zero from missing. |
| A-11 | GHG/SSP physical parameterization and crop-score assumptions were not sufficiently validated. | `paleo_agro_system.py`, `paleo_master_cli.py`, crop scoring code | Separate measured data, scenario assumptions, heuristic indices, and physical model outputs; document limitations and validate formulas/units. | Open scientific-method review; no formula should be changed without equation-level review and tests. |
| A-12 | GPR posterior standard deviation was at risk of being presented as total reconstruction uncertainty. | `ml_paleo_ensemble.py`, result/API/UI output paths | PR #2 describes labelling model SD only and extrapolation flags; full chronology/analytical uncertainty propagation remains outstanding. | Verify current output labels and UI/API exposure. |
| A-13 | Data lineage and contracts were incomplete across datasets and derived results. | `data/dataset_registry.json`, `schemas/`, `audit_data_registry.py`, `ProvenanceRun` | PR #2 adds registry/schema/audit work; runtime manifest and source-level completion remain to be checked. | Review source coverage, hashes, parser versions, licences, and result-to-input lineage. |
| A-14 | UI/API could fail or show blank output when a query has no usable data; numeric zero must remain distinct from missing. | Frontend and API response/rendering paths; exact current files/functions not yet re-identified | Return structured empty results and render a visible table state `No data`; preserve `0` as a valid numeric value. | OPEN — locate exact current render paths, implement and test. |
| A-15 | δ18O source ingestion requires source-preserving checks: NOAA/clean CSV match, age units, uncertainty, original values, duplicates/invalids, measured vs interpolated distinction, provenance. | NOAA files under `data/`, `clean_ks06a.csv`, `clean_ks08.csv`, `clean_ton1.csv`, `clean_ton2.csv`; PR #17 module | PR #17 adds isolated ingestion/audit code; does not alter the reconstruction formula. | Open PR; validate all seven agreed checks and then fix demonstrated issues one at a time. |

## B. Pull-request and branch integration register

| PR | Branch | Current GitHub state at register creation | Scope / risk | Required disposition |
|---|---|---|---|---|
| #1 | `fix/restore-openAnalysis-script` | Historical context: open PR; one-line script-tag fix in `app_web.py`; no CI tests; Render not verified. Current state must be fetched again. | Frontend `openAnalysis()` script loading; local working tree had unrelated `__pycache__` modifications/deletion and untracked `.gitignore`. | Recheck PR/current main and preserve local uncommitted changes. Verify JS and browser behavior before merge. |
| #2 | `work/phase-1-stability` | Open, 91 commits, 31 files, `mergeable=false`; base SHA is old. | Large mixed PR: API/security, provenance, datasets, proxy/ML and docs; unsafe to merge wholesale. | Diff by file/commit; cherry-pick only independently reviewed, non-duplicate changes into bounded PRs. |
| #13 | `cleanup/remove-confirmed-synthetic-caches` | Open, unmerged; proposes 663 file removals. | Conflicts with user instruction to preserve files and deactivate use instead of deleting. | Do not merge. Reuse its evidence only; implement reversible preservation/deactivation on a separate branch. |
| #14 | `fix/p0-strict-proxy-interpolation-2026-12-12` | Open draft; base is PR #13 cleanup branch. | Strict proxy interpolation and unknown-forcing guards. | Review tests and code; rebase/recreate against safe base without PR #13 deletions. |
| #15 | `feature/p1-baseline-validation-2026-12-12` | Open draft; base is PR #14 branch. | Climatology/persistence baselines. | Review and integrate only after P0 changes have a safe base. |
| #16 | `feature/p1-temporal-cv-leakage-2026-12-12` | Open draft; base is PR #15 branch. | Tree-ring look-ahead leakage correction. | Review broader leakage paths; integrate after dependencies are resolved. |
| #17 | `feature/d18o-source-preserving-ingestion-2026-12-12` | Open draft; base is `main`; 3 files changed. | Isolated δ18O ingestion, tests, and audit script. | Review seven agreed checks; do not merge until validation and user approval. |

**Important:** GitHub's PR metadata may expose a non-null synthetic/test merge commit SHA while `merged=false`. Treat the explicit `merged` / `merged_at` state as authoritative; do not report a PR merged based only on `merge_commit_sha`.

## C. Cache preservation and deactivation plan

PR #13's 663 deletion candidates were mapped in `P13_QUARANTINE_DEPENDENCY_AUDIT_2026-12-12.md`. The audit is documentation-only; no files were actually moved or disabled by that report.

Categories and known consumers:
- `data/era5_safe_daily_*.json`: `paleo_master_cli.py::_pm_safe_era5_daily`; provenance sidecar, source, request URL/coordinates, timestamp, variables, SHA-256, array integrity and coverage are required.
- `data/era5_master_*.csv`: `paleo_master_cli.py::get_era5_full`; sidecar and checksum validation required; header-only files are rejected/rebuilt.
- `data/era5_local_seasonal_*.json`: no active exact-prefix reader found in the bounded scan; full reference scan still required.
- `data/era5_local_master_*.json`: no active exact-prefix reader found in the bounded scan; full reference scan still required.
- `data/external_sources/glofas_*.json`: `integrate_all_external_sources.py::get_glofas_baseline`; requires source/provenance metadata, units, coordinates, dates and valid discharge values.
- Soil legacy files: `soil_self_healing.py` and `paleo_master_cli.py::get_soil_profile`; only explicitly sourced, non-fallback and correctly classified cache records may be used.

Proposed quarantine layout (not implemented):
`data/_quarantine/pr13_2026-12-12/` with category folders and a manifest recording original path, preserved path, SHA-256, size, category, reason and sidecar presence. Move one category at a time only after all readers are identified and regression tests prove the active code cannot consume quarantined records. Never fabricate provenance sidecars.

## D. δ18O agreed seven-point workstream

1. NOAA original data vs cleaned CSV compatibility.
2. BP vs ka BP units and conversion.
3. Preserve age uncertainty.
4. Ensure original isotope values are not altered.
5. Detect duplicate and invalid values.
6. Distinguish interpolated values from measured values.
7. Provenance for all results.

Each item receives PASS / FAIL / NOT VERIFIED based on evidence. This status is not an additional audit task. The source-ingestion PR is isolated and must not silently change the existing reconstruction formula.

## E. Execution order

1. Complete historical audit/commit/PR inventory and update this register with exact file/function/test evidence. Do not invent missing Terminal outputs; mark them NOT VERIFIED until recovered.
2. Revalidate each high-priority finding against current `main` and branch heads.
3. Implement one bounded fix at a time on a dedicated branch; run targeted tests and relevant regression suite.
4. Review PR #2 and PR #13–#17 by dependency and diff; no blind or wholesale merge.
5. Preserve and reversibly deactivate selected files; never delete originals.
6. Fix API/frontend empty-result behavior and explicitly test that numeric zero renders as `0`, not `No data`.
7. After user approval, merge reviewed changes in dependency order; verify Render branch, build, deploy, and live behavior separately.

## F. Evidence and limits

- Repository inventory: `P2_REPOSITORY_INVENTORY_2026-12-12.md` on `feature/p2-repository-audit-2026-12-12`.
- Cache dependency audit: `P13_QUARANTINE_DEPENDENCY_AUDIT_2026-12-12.md` on `feature/p13-preserve-and-disable-caches-2026-12-12`.
- PR #2–#17 descriptions and changed-file lists were inspected for this register.
- Historical Terminal reports/outputs for every one of the approximately 20 prior checks have not all been recovered in the current session. Therefore this is a working register, not a claim that the historical inventory is complete.
- No application code, source data, or cache files are modified by this register.
- No PR has been merged and no Render deployment has been triggered as part of this register creation.


## G. Reconciliation against current main — 2026-12-12

**Current main commit checked:** `47e5abd56948cc9c65a6506f6532159627a4a094`.  
The following file contents were fetched directly from `main`; statuses below refer to that snapshot, not to an unverified local checkout.

### G1. Finding-by-finding status

| ID | Current-main evidence | Reconciliation status | Remaining action |
|---|---|---|---|
| A-01 | `soil_self_healing.py::get_soilgrids_profile` accepts a recent `ISRIC_SoilGrids_v2` cache only when `is_fallback=False`; it fetches live data otherwise and returns `None` on unavailable data. Current inspected implementation contains no active IDW computation; the term appears only in an explanatory rejection note. | **PARTIAL** — verified SoilGrids/cache handling exists; the historical IDW-specific path is not reproduced in the inspected current-main function. | Trace all current SoilGrids callers and determine whether any IDW output is still generated elsewhere. Do not invent IDW provenance for a path that is not active. |
| A-02 | `soil_self_healing.py::_load_cache`, `_save_cache`, and `_background_heal` instrument cache read/write and healing outcomes; `tests/test_cache_provenance.py` covers cache success, corrupt JSON and write failure. | **IMPLEMENTED IN MAIN (bounded scope)** | Add/retain runtime tests for the background worker and API-triggered path; current evidence does not establish a successful live SoilGrids request. |
| A-03 | `provenance_runtime.py::ProvenanceRun` records source, fallback, interpolation, missing-source and cache events, including SHA-256 for recorded file paths; SoilGrids loaders reject unverified legacy cache entries. | **PARTIAL** — core recorder and cache guards are present; coverage is not universal across all callers. | Close the provenance gaps listed under A-13. |
| A-04 | `paleo_master_cli.py::get_era5_full` validates ERA5 master sidecars and CSV SHA-256; `seasonal_paleo.py::_local_seasonal_era5_bytes` validates source/model/URL/coordinates/hash. GloFAS reader also requires a provenance sidecar. The 663 PR #13 candidate files have not been reversibly quarantined on main. | **PARTIAL** — invalid-cache rejection exists; preservation/deactivation is not implemented. | Keep original files; finish full consumer scan, manifest and one-category-at-a-time reversible deactivation on a separate branch. |
| A-05 | `integrate_all_external_sources.py::get_glofas_baseline` rejects absent/incomplete sidecars, wrong source/product/units/coordinates/coverage/hash and invalid discharge. However `paleo_master_cli.py` and `ml_paleo_ensemble.py` still compute River Q with `max(1.0, ...)`. | **PARTIAL** — GloFAS source validation is present; the 1.0 m³/s model-output floor remains. | Review the River Q equation and zero/low-flow semantics; change only after a domain-justified test is specified. |
| A-06 | Synthetic offline response generators remain in current-main legacy modules: `soil_self_healing.py::_uzpaleo_offline_urlopen` (enabled by `UZPALEO_ENABLE_SYNTHETIC_OFFLINE=1`), and corresponding generators in `multi_proxy_paleo_engine.py`, `paleo_feels_like_system.py`, and `site_paleo_analyzer.py`. | **OPEN** — the cleanup code is not on main; PR #13 remains unmerged. Some generators are still callable by legacy module paths. | Remove/disable synthetic runtime responses without deleting the original cache/data files; ensure test fixtures remain explicitly isolated. |
| A-07 | `paleo_master_cli.py::interp_val` now interpolates only within coverage and raises outside it; `ml_paleo_ensemble.py::build_feature_vector` rejects missing/empty cave proxy series. But the master reconstruction still substitutes `0.0` for missing Guliya and falls back to the embedded forcing value when solar data are absent. | **PARTIAL** — strict cave interpolation is present; other missing-proxy fallbacks remain. | Integrate the fail-closed guards safely; PR #14 is open and based on PR #13's deletion branch, so it cannot be merged wholesale. |
| A-08 | Current `ml_paleo_ensemble.py` uses a chronological 80/20 holdout and reports MAE/RMSE; `uzpac/science/validation_baselines.py` and `tests/test_validation_baselines.py` are absent from current main (404 on fetch). | **OPEN** — no climatology/persistence benchmark implementation is on main. | Review PR #15 after rebuilding its dependency chain on a safe base; require identical folds for model and baseline comparisons. |
| A-09 | Current `ml_paleo_ensemble.py::build_feature_vector` calculates tree-ring values from `range(y-half, y+half+1)`, which includes years after target year `y`. | **OPEN / CONFIRMED** — centred window still permits future observations. | Review and test a trailing-only/as-of window; PR #16 is not merged and is downstream of PR #15. |
| A-10 | Current `data/master_220_sites.json` contains 220 records. Direct count: 220 empty `region`, 220 empty `period_start_ce`, 220 empty `period_end_ce`, 220 empty `geo_unit`; `avg_T_C=0` count is **0**, so the historical claim of 201 zero values is no longer true for this main snapshot. `audit_site_registry.py` explicitly reports missing metadata without filling it. | **PARTIAL** — the earlier zero-value finding is not reproduced; region/period/geo-unit gaps remain. | Preserve unknown metadata; link authoritative site/period evidence and fill only values with sources. Re-run the audit in strict mode after sourced curation. |
| A-11 | `integrate_all_ghg_sources.py` explicitly declines inventory consensus and SSP extrapolation because harmonization inputs are insufficient. Separately, `build_dual_ssp_dashboard.py` contains a linear proxy/CO₂-forcing projection using `ln(CO₂/280)`; `ML_METHODS.md` still describes crop suitability as a heuristic. | **OPEN / NOT SCIENTIFICALLY VALIDATED** — the repository has both a fail-closed GHG comparison path and a separate simple SSP projection path; their scientific scope and validation are not reconciled. | Review units, baselines, scenario downscaling, target variable, calibration and out-of-sample skill before presenting the dashboard as a forecast. |
| A-12 | `ml_paleo_ensemble.py` sets `Uncertainty_C = gpr_t_std`; `ML_METHODS.md` correctly states this is GPR model SD only, not total reconstruction uncertainty. The UI anomaly text describes it as RF/GBR/GPR “ensemble spread”, which does not match the stored GPR SD. The inspected ML output record has no `Extrapolation_Flag` field. | **PARTIAL / LABEL MISMATCH CONFIRMED** | Correct the uncertainty label and expose limitations consistently in API, tables, charts and exports; add extrapolation flags only when their definition is explicit. |
| A-13 | `ProvenanceRun` is used by ML, seasonal and master reconstruction code and writes per-run JSON files with source events and hashes for recorded files. But `run_ml_reconstruction` calls `get_glofas_baseline(lat, lon)` and `get_era5_full(lat, lon)` without passing the run recorder; `/api/run_all` response includes `soil_provenance` but not the ML/seasonal manifests. The static report in `app_web.py` still says per-run hashes are not retained, which conflicts with the code that writes manifests. | **PARTIAL / COVERAGE AND DOCUMENTATION GAPS CONFIRMED** | Pass the run recorder to all relevant loaders, link manifest paths/IDs to API output, and update stale report text after behavior is tested. |
| A-14 | `app_web.py::renderAnalysisData` immediately reduces `ml_records`, accesses `ml[0].Best_Crop`, and maps both result arrays without empty-array guards. The `/api/run_all` handler serializes CSV rows but has no explicit empty-result state. | **OPEN / CONFIRMED** — an empty result can cause NaN/undefined UI behavior or a JavaScript exception; there is no dedicated table-level `No data` state. | Add a structured empty response and table rendering for `No data`; test that numeric `0` remains rendered as zero. |
| A-15 | PR #17 is open and unmerged, based directly on current main, with three changed files: `scripts/audit_d18o_sources.py`, `tests/test_d18o_ingestion.py`, and `uzpac/science/d18o_ingestion.py`. | **OPEN** — its proposed source-preserving ingestion is not on main. | Review the branch and complete the seven agreed δ18O checks before considering integration. |

### G2. Pull-request reconciliation

| PR | Current state | Current-main interpretation |
|---|---|---|
| #1 | Closed, merged 2026-12-11 | Script-tag / `openAnalysis` fix is integrated; PR changed `.gitignore` and `app_web.py`. |
| #2 | Open, 91 commits, 31 files, `mergeable=false`, old base | Do not merge wholesale; mine only unique, still-needed changes after file-level comparison. |
| #3–#9 | Closed, merged | Their fixes are part of main's history; verify current behavior rather than reapply. |
| #10 | Closed, not merged | Some related cache/API hardening appears in the later merged #11/#12 code and tests; do not treat #10 itself as merged. |
| #11 | Closed, merged 2026-12-12 | Broad engineering/data-provenance hardening is integrated. |
| #12 | Closed, merged 2026-12-12 | Render routing/API diagnostics are integrated; regression tests exist. |
| #13 | Open, unmerged; 669 changed paths including 663 deletion candidates | Do not merge: deletion plan conflicts with the preservation requirement. |
| #14 | Open; base is PR #13 branch | Review only after recreating/rebasing on a safe base that preserves files. |
| #15 | Open; base is PR #14 branch | Dependent baseline-validation change; not on main. |
| #16 | Open; base is PR #15 branch | Dependent tree-ring leakage change; not on main. |
| #17 | Open; base is main | Independent δ18O ingestion branch; not on main. |

### G3. Main-branch CI evidence and limits

- Main commit checked: `47e5abd56948cc9c65a6506f6532159627a4a094`.
- GitHub Actions run `48965405817`, workflow `scientific-validation`: **completed / success**.
- Its steps passed: Python compile, unit/regression tests, JavaScript syntax, scientific JSON contract validation and Ruff lint.
- The combined commit-status endpoint returned no separate status entries; the workflow run above is the positive CI evidence.
- Passing CI establishes that the configured checks passed. It does **not** establish scientific validity of formulas, completeness of provenance, real upstream availability, successful live Render behavior, or completeness of the historical Terminal audit archive.

### G4. Reconciliation conclusion

The current main is materially more hardened than the earlier baseline: provenance recording, source/hash-checked cache readers, API request validation, route diagnostics, and strict cave-proxy interpolation are present. However, the comparison confirms several real remaining defects: synthetic legacy response generators remain; missing Guliya/solar values can still be substituted; tree-ring windows still include future years; River Q is floored at 1.0 m³/s; site metadata remains empty; the uncertainty field is mislabeled in the UI; some ML inputs are absent from the run provenance; and empty result arrays are not safely rendered.

**No runtime code, source data, cache file, branch merge, or Render deployment was changed during this reconciliation.** This section is a code/metadata review of the GitHub `main` snapshot; live application behavior remains unverified.
