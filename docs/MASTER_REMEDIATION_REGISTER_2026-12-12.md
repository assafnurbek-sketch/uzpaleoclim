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
