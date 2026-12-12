# UzPaC A0–A9 systematic hardening — audit baseline

Date: 2026-12-12  
Audit base: `main` at `5f6b35286539eec999f1c110b9563b938394dece`  
Working branch: `work/a0-a9-systematic-hardening`  
Status: **A0 inventory in progress; no production code changed**

## Purpose

This workstream establishes a reproducible architecture and scientific-reliability baseline before changing runtime behavior. The intended target is a modular monolith with stable contracts, explicit evidence provenance, validated scientific inputs, automated regression protection, and independently testable M01–M15 modules.

No merge to `main`, no production deployment, and no fabricated scientific provenance are part of this workstream.

## Repository inventory (verified from the recursive Git tree)

- 1,094 tracked paths.
- 100 Python files: 95 at repository root and 5 under `tests/`.
- Python source size: approximately 766 KB.
- 749 files under `data/`: 482 JSON, 238 CSV, 27 TXT, 1 XLSX, and 1 DS_Store.
- 185 tracked files under `results/`.
- 1 GitHub Actions workflow.
- 5 test files on `main`.
- `app_web.py` is approximately 186 KB.
- `requirements.txt` currently lists only `gunicorn`.
- No `pyproject.toml`, `setup.cfg`, `tox.ini`, or dependency lockfile was found in the tree.
- `.gitignore` currently contains only `__pycache__/`.
- Tracked generated artifacts include root/data `.DS_Store` files and `__pycache__/*.pyc`.
- Data, cache, generated output, and legacy artifacts are not consistently separated.

## Initial high-priority findings

### A0-01 — Provenance vocabulary contract mismatch
**Severity: Critical integration defect**

`provenance_runtime.py` accepts only `OBSERVED`, `PROXY`, `RECONSTRUCTED`, `MODELLED`, `SCENARIO`, `SYNTHETIC`, `UNAVAILABLE`, and `UNKNOWN`. However, `seasonal_paleo.py` records ERA5-Land input as `EXTERNAL_DATA`; `integrate_all_external_sources.py` also records verified GloFAS input as `EXTERNAL_DATA`. The scientific evidence registry itself includes `EXTERNAL_DATA`, but the runtime recorder does not. `ProvenanceRun.record()` rejects an unrecognized class with `ValueError`.

**Impact:** a valid seasonal/GloFAS data path can fail during provenance recording. In the current `main`, the analysis API does not catch endpoint exceptions, so this can surface as an empty/failed response and proxy 502. PR #10 adds error handling but classifies `ValueError` as HTTP 400, which would mislabel this internal contract defect as a user input error.

**Required action:** define one canonical evidence-class schema and validate runtime, registry, module adapters, and API error categories against it. Add a cross-module integration test that records every supported evidence class through the real loader path.

### A0-02 — Soil fallback returns numerical scores without observed SoilGrids evidence
**Severity: Critical scientific-integrity risk**

`soil_self_healing.py` can return a score from local inverse-distance interpolation, an elevation-based regional GeoModel, or hard-coded offline defaults when the SoilGrids request fails. The GeoModel and offline defaults are explicitly marked as fallback in the cache, but the public function returns a numeric score to callers. The module also creates an SSL context with certificate verification disabled.

**Impact:** downstream comparison and analysis can consume a plausible-looking soil score that is not a SoilGrids profile. A numerical value alone does not communicate that the result is fallback/modelled or unsuitable for scientific inference.

**Required action:** remove insecure TLS handling; separate observed/modelled SoilGrids inputs from estimated fallback products; make scientific endpoints reject fallback values unless a method explicitly allows them and the output carries a distinct evidence class and uncertainty.

### A0-03 — Download route does not enforce resolved path containment
**Severity: High security risk**

The `/download` handler checks whether the supplied string starts with `results/` and whether that path exists, then opens it. It does not resolve the path and verify that the resolved target remains inside the results directory.

**Impact:** path traversal may allow reading files outside the intended results directory if a crafted path passes the string-prefix check.

**Required action:** resolve the candidate path, require it to be a descendant of the resolved results directory, allowlist extensions/content types, and add traversal regression tests.

### A0-04 — Import-time data processing and file writes
**Severity: High reliability/architecture risk**

`integrate_all_external_sources.py` loads proxy files and writes `data/integrated_external_proxies.json` at module import time. It is imported by core analysis modules. `integrate_all_ghg_sources.py` performs input reads, consensus calculations, and result writes at module top level. Several prototype pipeline scripts also execute file operations at top level.

**Impact:** importing a library can mutate repository data or fail because a working-directory-relative input is absent. Tests, web startup, CLI execution, and module reuse can therefore have hidden side effects.

**Required action:** move executable workflows into explicit functions/CLI entry points guarded by `if __name__ == "__main__"`; make imports declarative and side-effect free.

### A0-05 — Runtime API is a large monolith and errors are not contained on main
**Severity: High reliability risk**

`app_web.py` combines HTML, CSS, JavaScript, route handling, file access, and orchestration. On `main`, `/api/run_all` and `/api/compare` execute analysis code without endpoint-level exception handling or a consistent response contract.

**Impact:** a scientific input failure can become an empty response/502, and frontend JSON parsing can obscure the original exception.

**Required action:** separate thin HTTP handlers from application services; standardize request/response schemas and typed error categories; preserve detailed server-side diagnostics without leaking internals.

### A0-06 — Stable archaeological site IDs are not used by comparison/UI keys
**Severity: High data-integrity risk**

`data/uzb_archaeological_sites.json` contains stable `site_id` values, but `compare_sites.py` creates keys as `site_{idx}` from array position. `app_web.py` similarly enumerates sites rather than using the stable identifier.

**Impact:** reordering or inserting a registry record can silently change UI/API keys for existing sites.

**Required action:** use immutable `site_id` as the canonical identifier everywhere; keep display labels and aliases separate; add registry-order-independence tests.

### A0-07 — Scientific methods contain unverified defaults, fallback substitutions, and empirical constants
**Severity: High scientific-validity risk**

The inspected core paths include examples requiring explicit methodological review:
- `paleo_master_cli.py`: missing tree-ring values contribute zero adjustment; missing Guliya values can become zero; missing solar input can reuse the second component of the natural-forcing tuple; natural forcing values are embedded in source code.
- `multi_proxy_paleo_engine.py`: interpolation outside coverage returns edge values and can fall through to zero; its forcing table is hard-coded.
- `paleo_agro_system.py`: duplicates proxy weighting/interpolation and uses empirical agroecological coefficients requiring sources and calibration.
- `ml_paleo_ensemble.py`: custom implementations are labelled Random Forest, Gradient Boosting, and Gaussian Process; the random-forest-like ensemble bootstraps rows but does not subsample features; GP uncertainty scaling includes a fixed heuristic factor. These methods require benchmark comparison and calibration before their metrics can be interpreted as scientific validation.
- `integrate_all_ghg_sources.py`: averages different inventories into a consensus and applies fixed linear SSP multipliers; units, category equivalence, inventory methodology, and scenario provenance require independent validation.

**Required action:** create method cards with equations, sources, parameter provenance, assumptions, calibration domain, uncertainty, and acceptance tests. Do not silently substitute missing proxy/forcing values.

### A0-08 — Duplicate/legacy analytical implementations and patch scripts
**Severity: High maintainability risk**

The repository contains parallel analytical implementations (`paleo_master_cli.py`, `paleo_agro_system.py`, `multi_proxy_paleo_engine.py`, `site_paleo_analyzer.py`, `paleo_query.py`, `paleo_feels_like_system.py`) with overlapping cave loading, spatial weighting, interpolation, climate acquisition, and report generation. Many `add_*`, `fix_*`, `make_*`, `update_*`, and `upgrade_*` scripts edit `app_web.py` or core files through direct string replacement.

**Impact:** multiple sources of truth and unreviewed patch scripts can cause behavior drift or overwrite unrelated edits.

**Required action:** map call sites and execution history before classifying files as active/legacy; consolidate shared domain logic only after characterization tests exist; archive one-off patchers rather than deleting them without review.

### A0-09 — CI does not compile the complete tracked Python codebase
**Severity: High quality-gate gap**

The workflow compiles a selected list of core modules and tests, not all tracked Python files. The audit status document reports that whole-repository compilation previously encountered syntax errors in pre-existing scripts, including `fix_river_snap.py`. The current `.gitignore` also allows generated artifacts to remain tracked.

**Impact:** broken maintenance scripts and inactive modules can remain unnoticed and may later be imported or executed.

**Required action:** classify executable/runtime/maintenance/legacy code, repair or archive invalid files, then compile all supported Python sources. CI should separately validate the production package and archived scripts.

### A0-10 — README contains shell-edit commands inside the documented instructions
**Severity: Medium documentation/reproducibility risk**

The current `README.md` includes an unfinished code fence and embedded shell heredoc that rewrites the README itself, followed by an execution command.

**Impact:** setup and usage instructions are ambiguous and cannot serve as a reliable entry point.

**Required action:** rewrite README after command-line interfaces and supported workflows have been verified.

## Initial file-family classification

- **Runtime/application core:** `app_web.py`, `uzpaleoclim.py`, `compare_sites.py`, `paleo_master_cli.py`, `ml_paleo_ensemble.py`, `seasonal_paleo.py`, `provenance_runtime.py`, `integrate_all_external_sources.py`, `soil_self_healing.py`.
- **Parallel/prototype analytical engines requiring call-site audit:** `paleo_agro_system.py`, `multi_proxy_paleo_engine.py`, `site_paleo_analyzer.py`, `paleo_query.py`, `paleo_feels_like_system.py`, GHG and Holocene scripts.
- **Maintenance patchers requiring archival/ownership review:** families beginning `add_`, `fix_`, `make_`, `move_`, `replace_`, `restore_`, `source_`, `compact_`, `update_`, and `upgrade_`.
- **Tests:** 5 test modules on `main`; coverage is currently narrow and does not provide complete module contract/integration protection.

This classification is preliminary. No file is to be deleted or archived until its entry points, references, and historical purpose are confirmed.

## PR #10 review note

PR #10 is still separate from `main`. Its proposed GloFAS provenance call also uses `EXTERNAL_DATA`, which is not accepted by the current runtime enum. Its tests check missing/incomplete cache metadata but do not test successful GloFAS provenance recording against the runtime class registry. The PR must be corrected and revalidated before merge consideration.

## A0 completion criteria

A0 is complete only when:
1. Every tracked Python file has a recorded role, entry point, import dependencies, side effects, and disposition.
2. Runtime import graph and duplicate function map are documented.
3. Data flow from raw source to normalized data, model inputs, outputs, and UI/API is traced.
4. Every high-risk finding has a precise source location, reproducible test or evidence, severity, and proposed remediation.
5. The inventory is reviewed against current `main` and the unmerged PRs.

## A1–A9 execution order

A1 project standards and repository hygiene.  
A2 canonical domain/evidence/data contracts.  
A3 gradual modular-monolith separation.  
A4 scientific method and data-path corrections.  
A5 M01–M15 module contracts and implementation.  
A6 full CI, unit, contract, integration, scientific regression, and security tests.  
A7 API/frontend separation and hardening.  
A8 reproducible DAG pipeline and run manifests.  
A9 end-to-end scientific validation and release readiness.

Each phase must preserve a tested baseline. Numerical methods must not be changed as incidental consequences of structural refactoring. Scientific method changes require their own documented justification and regression/validation design.


### A0-11 — ML report template references metric keys that are not returned
**Severity: Critical runtime defect**

In `ml_paleo_ensemble.py`, `train_top3_models()` returns metric keys such as `validation_mae_T` and `validation_mae_P`. Later, `run_ml_reconstruction()` builds its HTML report using `metrics['mae_T']` and `metrics['mae_P']`. Those keys are not present in the returned dictionary.

**Impact:** after model training and CSV generation, HTML report construction can raise `KeyError`. The current `main` API does not catch that exception, so `/api/run_all` can fail even when upstream data and model fitting succeed.

**Required action:** define a typed metrics result contract and use it consistently in CLI, report generation, API serialization, and tests. Add a test that executes the full report-generation path with deterministic fixture inputs and verifies both CSV and HTML outputs.

### A0-12 — Seasonal ERA5-Land source recording uses a rejected evidence class
**Severity: Critical runtime/integration defect**

`seasonal_paleo.py::_local_seasonal_era5_bytes()` records its validated ERA5-Land input with `provenance_class="EXTERNAL_DATA"`. The current runtime registry rejects that value. This is a direct main-branch issue, independent of PR #10.

**Impact:** a seasonal calculation can fail at provenance recording after obtaining and validating its input data. The error is a `ValueError`, not a missing-input condition; PR #10's generic mapping would incorrectly report it as HTTP 400.

**Required action:** resolve the canonical evidence-class mismatch first, then add a seasonal integration test that verifies successful data loading, provenance recording, and result generation.


## CI evidence checked during A0

PR #10 head commit `86850490bd1946494e5a1ddaa66e2e8fc005e4eb` has a successful GitHub Actions run (`scientific-validation`, run `48919186791`). The job log confirms:
- the selected-file compile command passed;
- 31 unittest cases passed.

This is a real positive result for the selected tests, but it does not close A0 or certify the repository:
- the compile command includes only `audit_site_registry.py`, `paleo_master_cli.py`, `paleo_agro_system.py`, `ml_paleo_ensemble.py`, `integrate_all_external_sources.py`, `seasonal_paleo.py`, `provenance_runtime.py`, and `tests/`;
- it does not compile all tracked Python files;
- the new GloFAS tests exercise missing/invalid sidecar rejection, not a valid sidecar followed by successful `ProvenanceRun.record_source()`;
- there is no end-to-end test that runs `run_ml_reconstruction()` through CSV and HTML generation, so the metric-key mismatch is not detected;
- the test log itself prints `Yuklangan tashqi proksilar...` during module import, confirming that importing the external-source module performs data loading/output work.

Therefore the correct statement is: **31 focused tests passed on PR #10; full-repository validation and cross-module scientific integration remain incomplete.**


### A0-13 — Stored cross-site scripting through public feedback
**Severity: Critical security risk**

In `app_web.py`, the feedback POST route stores user-supplied `author`, `category`, and `text` values in `data/suggestions.json` (around line 3267). The frontend `renderFeedbackItems()` inserts those values directly into an `innerHTML` template (around line 2690), without HTML escaping or safe DOM text insertion.

**Impact:** a submitted feedback entry can contain HTML/JavaScript that is executed in the browser of other users viewing the feedback list. This is a stored XSS path.

**Required action:** render untrusted values with `textContent`/DOM nodes or a rigorously tested HTML-escape function; validate input lengths and content types server-side; add a security regression test using HTML/script payloads. Treat existing stored feedback as untrusted and render it safely.


### A0-14 — Multiple archaeological-site registries and index-derived keys
**Severity: High data-integrity/architecture risk**

Site information is represented in several places, including `UZB_PRESETS` in `uzpaleoclim.py`, `data/uzb_archaeological_sites.json`, and the 220-site master registry used by calibration/GHG scripts. The web and comparison loaders enumerate `uzb_archaeological_sites.json` into `site_0`, `site_1`, etc., rather than using the immutable `site_id` already present in the records.

**Impact:** site identity and metadata can diverge between CLI, web, comparison, and 220-site analytical workflows. Array order becomes an accidental identifier.

**Required action:** identify one canonical site registry and define versioned adapters for each consumer. Keep immutable `site_id` as the key; treat presets as aliases/views, not independent authoritative records. Add consistency tests across all consumers.

### A0-15 — Comparison pipeline assumes non-empty and aligned outputs
**Severity: High runtime/data-quality risk**

`compare_sites.py` silently skips unknown site keys, then assumes `summary_rows` is non-empty when reading `summary_rows[0]`. It divides seasonal aggregates by the number of ML rows rather than independently checking the seasonal row count. Empty or mismatched output files can therefore cause exceptions or biased averages.

**Impact:** invalid site selections or partial module output can crash the comparison endpoint; different ML/seasonal time series lengths can produce incorrect statistics without an explicit warning.

**Required action:** validate requested site IDs up front; require non-empty results; align series by explicit year keys; verify one-to-one year coverage before aggregation; return typed partial/blocked statuses rather than silently skipping.

### A0-16 — ML input provenance is not captured as a complete run record
**Severity: High reproducibility risk**

`run_ml_reconstruction()` loads cave proxies, tree rings, Guliya, solar TSI, GloFAS, and the annual climate baseline, but does not create/pass a `ProvenanceRun` for those inputs. The web endpoint's `soil_provenance` records only the soil path; it is not a manifest for the ML calculation. The seasonal module writes its own provenance file, but the API does not expose a unified run manifest tying the ML and seasonal results to the same run ID, code version, data hashes, methods, and parameters.

**Impact:** a published ML result cannot currently be reconstructed from a complete, unified record of every input and transformation.

**Required action:** introduce a run context/manifest at the application-service boundary and pass it through every source loader and transformation. The manifest must include input hashes, source/version, coverage, units, evidence class, method/parameter version, code SHA, output hashes, and explicit unavailable/fallback events.


### A0-17 — PR #10 maps all ValueError exceptions to invalid user requests
**Severity: High API contract risk (PR #10 review)**

PR #10's `_send_api_error()` maps every `ValueError` to HTTP 400 `invalid_request`. In this codebase, `ValueError` is also used for scientific conditions such as empty proxy series and requests outside proxy coverage. Those are data/coverage blockers, not necessarily invalid user parameters.

**Impact:** the frontend and monitoring can misreport scientific input unavailability as a client request error, making diagnosis and operational reporting misleading.

**Required action:** use explicit exception types for request validation, missing/unverified scientific inputs, out-of-coverage data, and unexpected internal failures. Map those types to stable API codes (for example 400, 422/503, and 500) and test each category. Avoid relying on broad built-in exception classes as domain error codes.
