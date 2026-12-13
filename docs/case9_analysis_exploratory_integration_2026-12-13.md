# Case 9 — Data analysis and exploratory execution integration

Date: 2026-12-13  
Base: `main` at Case 8 merge commit `70a4943c6c78355fe6e8eab328193f4cf9990125`

## Scope implemented

### 1. Data analysis API and UI

- Added `GET /api/data_analysis?start=<CE>&end=<CE>`.
- The endpoint reuses the existing readiness and dataset-inventory mechanism. It reports registry entries, nominal coverage, descriptive proxy statistics, source-match metadata, formula diagnostics, calibration status, and recorded limitations.
- The analysis button in both the embedded `app_web.py` page and `frontend/index.html` now calls the descriptive inventory endpoint.
- No proxy-to-climate transfer, ML fitting, or reconstruction is run by this endpoint.
- Removed the unreachable legacy `/api/run_all` reconstruction implementation from the web handler. The route remains fail-closed for old clients.

### 2. Formula registry and runtime allowlist

- The existing 48-formula registry remains the source of truth.
- Runtime exploratory allowlist is explicitly enumerated and checked against each formula's `mode_permissions.exploratory_reconstruction` value.
- Registry currently permits 10 formulas for labelled exploratory use; six have dedicated safe runtime implementations in this change:
  - `ISO-005`: archive-preserving centering and binning;
  - `ISO-006`: interpolation strictly inside anchor coverage;
  - `AGRO-001`: temperature-multiplier ET0 estimate and aridity ratio with matching units and time support;
  - `HOL-001`: archive-specific centering and 100-year bins;
  - `AGRO-003`: GDD10 from supplied daily temperatures and explicitly heuristic PET;
  - `TR-004`: log-linear detrending fitted only on 1959–1980.
- Four registry-allowlisted formulas do not receive guessed implementations:
  - `SOIL-001` and `AGRO-002`: exact reproducible weights/parameter contracts are not available in the registry;
  - `ML-001` and `ML-002`: use the dedicated benchmark/readiness pipeline and require a verified training matrix rather than an arbitrary formula payload.
- All other formulas remain blocked by the registry/runtime allowlist. No `eval` or `exec` is used.

### 3. Exploratory API

- Added `POST /api/exploratory_calculate`.
- Requires explicit opt-in, a single formula ID, registry permission, a runtime implementation, declared source metadata, and formula-specific input validation.
- The input payload is hashed with SHA-256. Source metadata supplied by the caller is explicitly labelled `DECLARED_NOT_INDEPENDENTLY_VERIFIED`.
- Results are labelled `EXPLORATORY / NOT VALIDATED`; scientific reconstruction and scientific approval are always false.
- No missing values are imputed, no interpolation extrapolation is allowed, and no unknown formula coefficients are invented.
- Unsupported-but-registry-allowlisted formulas return a blocked response rather than a guessed calculation.

### 4. Fergana–Chach–Ilak evidence comparison

- Added `GET /api/oasis_comparison?start=<CE>&end=<CE>`.
- The endpoint compares the existing Fergana Valley and Tashkent Oasis (Chach–Ilak) comparison units using the current comparison registry, evidence-group statuses, and dataset inventory.
- It does not use bounding boxes to confirm site membership, does not assign remote proxy archives to either oasis, and does not infer a shared time window.
- Because the current registry has no authoritative period-specific polygons, resolved site membership, regionally validated proxy series, or established common interval, the endpoint reports an evidence inventory and blocks numeric climate ranking.
- The old `/api/compare` model-output route is fail-closed. The UI comparison button now calls the evidence endpoint and does not call legacy reconstruction functions.

### 5. ML readiness

- Added `GET /api/ml_readiness` and included its report in the data-analysis response.
- Existing RF/GBR/GPR benchmark code remains available, but the repository inventory does not contain a verified complete target-plus-feature training matrix.
- The registered site ERA5 daily acquisition artifact is pending; legacy ERA5 caches are marked unverified and remain ineligible for ML training.
- Therefore the API reports `BLOCKED_NO_VERIFIED_TRAINING_MATRIX`. No synthetic test data is substituted for real training data.

## Validation added

- `tests/test_evidence_analysis.py`: checks 48-formula inventory, 10-formula exploratory allowlist, six runtime implementations, ML data-readiness block, and evidence-gated oasis comparison.
- `tests/test_exploratory_execution.py`: checks opt-in, source declaration, formula allowlist, interpolation limits, archive-preserving centering, unit/time matching, no synthetic daily cycle, and tree-ring calibration-period completeness.
- `tests/test_render_route_regressions.py`: exercises the data-analysis, oasis-evidence and ML-readiness HTTP routes, and confirms legacy routes remain blocked.
- Scientific-validation CI now includes the new modules and tests in its Ruff lint command; the existing full unit-test and JavaScript syntax checks also cover the change.

## Scientific status and remaining limits

- No formula or model is scientifically approved by this change.
- No existing source dataset, proxy value, cache, or result is deleted or rewritten.
- No regional numerical climate comparison is claimed.
- ML model fitting remains blocked until source-verified target and feature data with matching temporal/spatial support are available.
- Four exploratory-permitted formula IDs remain without a dedicated runtime implementation for the reasons above.
- Passing software tests will demonstrate implementation behavior only; it will not constitute scientific validation.

## API summary

| Route | Behavior | Status |
|---|---|---|
| `GET /api/data_analysis` | Read-only real-data inventory and diagnostics | Available |
| `GET /api/oasis_comparison` | Fergana–Chach–Ilak evidence matrix | Available; numeric comparison evidence-gated |
| `GET /api/ml_readiness` | Real-data training readiness | Blocked until verified matrix exists |
| `POST /api/exploratory_calculate` | Explicit formula allowlist runner | Available for six implemented formulas |
| `GET /api/calculation_readiness` | Existing three-mode policy diagnostics | Preserved |
| `GET /api/run_all` | Legacy reconstruction | Disabled |
| `GET /api/compare` | Legacy model-output comparison | Disabled |
