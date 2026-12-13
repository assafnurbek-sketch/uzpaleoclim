# UzPaC A1–A9 implementation record

This document records the implementation boundary for the A1–A9 hardening work.
It distinguishes delivered infrastructure from scientific modules that remain
specifications or blocked work. A specification is not evidence that a module
has been implemented or scientifically validated.

## A1 — Project standards and repository hygiene
- Added `pyproject.toml`, Python >=3.11 declaration, package discovery, Ruff baseline.
- Added development-only dependency manifest and repository ignore rules.
- Replaced the malformed README with verified setup, test, scientific-status, and
  release-safety guidance.
- CI uses Python 3.11 and explicit validation steps.
- Tracked legacy/generated artifacts are not deleted in bulk because some may be
  inputs to historical analyses. Cleanup requires lineage and call-site review.

## A2 — Domain and data contracts
- Added typed evidence vocabulary and dataset evidence record.
- Added strict calibration eligibility: only reviewed OBSERVED, PROXY,
  EXTERNAL_DATA, or RECONSTRUCTED evidence is eligible.
- Added method-card and run-manifest dataclasses with coordinate and period checks.
- Added JSON Schemas for run manifests and module contracts.

## A3 — Module decoupling
- Added a shared scientific utility module for proxy-site coordinates, inverse-
  distance weights, and strict within-coverage linear forcing interpolation.
- Both the master and multi-proxy engines now call the same implementation.
- The legacy forcing table was verified to contain the same 21 values in both
  engines and is stored once. It remains UNKNOWN evidence: its primary source,
  calibration and uncertainty are not established.
- The duplicated reconstruction engines, proxy-composite equations, climate
  response coefficients, output schemas and data adapters are still not merged.
  No single engine is declared scientifically canonical.

## A4 — Scientific method and data-path integrity
- Unified runtime provenance vocabulary with the evidence registry, including
  EXTERNAL_DATA, DERIVED, and SYNTHETIC_TEST.
- Legacy SYNTHETIC remains accepted only for backwards-compatible audit records.
- Corrected the ML HTML report to use the metric keys actually returned by the
  training/validation routine.
- Comparison now rejects unknown site IDs, empty results, duplicate years, and
  mismatched ML/seasonal year coverage; seasonal averages use their own row count.
- Site selectors and comparison defaults now use stable `site_id` values while
  retaining old `site_N` aliases for saved selections.
- No empirical coefficient, proxy chronology, or reconstruction formula was
  changed without source/calibration evidence.
- SoilGrids now uses the platform's default certificate-verifying TLS context,
  requires all four requested properties (SOC, clay, sand, pH), rejects
  out-of-range/incomplete profiles, and no longer returns cached fallback,
  IDW, elevation-model, or offline-default values as a soil score. If a valid
  SoilGrids profile is unavailable, the result is null and provenance records
  the missing source. Legacy empirical bonitet scoring remains unvalidated.
- The comparison export represents unavailable soil scores as blank/— rather
  than a numeric fallback.
- GHG integration no longer averages OWID, PRIMAP and EDGAR values into an
  unsupported "consensus" or applies fixed SSP multipliers to create 2100
  estimates. The script now runs only when invoked (no import-time file I/O),
  keeps source series separate, converts PRIMAP only when the row identifies a
  Gg CO2-equivalent aggregate, and labels EDGAR values as raw with unverified
  units. Cross-inventory harmonization and SSP downscaling are explicitly
  withheld pending metadata and a defensible method.
- No synthetic provenance was fabricated for existing source files.

## A5 — M01–M15 module contracts
- Added a 15-module contract registry derived from the existing evidence registry.
- Every module is explicitly marked `specification_only`; outputs and dependencies
  are not guessed where not yet established.
- The contracts define evidence needs, validation criteria, known blockers, and
  an explicit uncertainty limitation.

## A6 — Automated quality gates
- Added schema validation script and tests for domain contracts.
- CI compiles supported runtime modules, runs unit tests, validates JSON Schemas,
  and lints the new package. Legacy patchers are not executed by CI.

## A7 — API and frontend hardening
- Added bounded request parsing for coordinates, periods, step size, and site count.
- Wired typed API error handling into `/api/run_all` and `/api/compare`, so
  untyped internal exceptions are no longer misreported as client 400 errors.
- Secured result downloads with resolved-path containment and CSV/HTML allowlisting.
- Replaced feedback `innerHTML` interpolation with DOM construction and
  `textContent`, including for previously stored feedback records.
- Added feedback payload size/type checks and atomic JSON replacement.
- Remaining blockers: synchronous long-running API operations, no job queue,
  no rate limiting/authentication policy, and no deployment-level request timeout.

## A8 — Reproducible pipeline and run manifests
- Added a serializable run-manifest contract carrying site, period, code version,
  method, parameters, inputs, outputs, and unavailable events.
- Master and seasonal workflows already emit runtime provenance audits.
- ML and multi-proxy workflows now also emit per-run provenance JSON files,
  including observed local proxy-file hashes, missing-file events, output hashes,
  and UNKNOWN classification for the embedded forcing table.
- These are not yet one unified manifest across every API request: adapters for
  all external sources, comparison orchestration, all caches, and API-level
  aggregation remain to be instrumented. A DAG scheduler is deferred until
  input/output dependencies are explicit.

## A9 — End-to-end scientific validation and release readiness
- Added automated contract tests, regression tests, schema validation, compile
  checks for the supported runtime set, and Ruff checks for the new package.
- GitHub Actions passed on the work branch after the shared-proxy and GHG
  fail-closed changes: 55 unit/regression tests, 2 JSON registry/schema
  validations, Ruff checks, and the supported-runtime compile step. These are
  software checks, not independent scientific validation.
- Full end-to-end report generation, independent proxy/chronology validation,
  pseudoproxy experiments, leave-one-site-out validation, uncertainty coverage,
  and deployment smoke tests remain release blockers.
- No result is labelled scientifically validated solely because unit tests pass.

## Release status
A1–A9 infrastructure foundations are committed on the work branch. This does
**not** mean all fifteen modules are implemented or scientifically validated.
Production code migration, end-to-end tests, and remaining API security fixes
must pass before release. Main merge and deployment require separate approval.


## Verified CI run

The latest completed full validation associated with the current work branch
reported:
- 55 unit/regression tests passed.
- 2 scientific registries validated against JSON Schema.
- Ruff checks passed for the new domain/API package and contract-validation code.
- Supported runtime and new package compile step passed.

The CI compile step deliberately excludes the known-corrupt legacy maintenance
script `fix_river_snap.py` and does not claim all 100 Python files are executable.


## Phase completion matrix (honest status)

| Phase | Status | Closure condition still outstanding |
|---|---|---|
| A1 | Foundation complete | Dependency lock and full legacy-artifact hygiene after usage/lineage review. |
| A2 | Foundation complete | Migrate every existing data adapter to typed dataset contracts. |
| A3 | Partial | Shared proxy weighting and forcing interpolation centralized; full engine/composite equation and adapter consolidation still outstanding. |
| A4 | Partial | SoilGrids fallback/TLS hardened and unsupported GHG consensus/SSP extrapolation removed. Empirical bonitet, EDGAR units, cross-inventory harmonization and proxy-method calibration still require source-backed resolution. |
| A5 | Specification complete, implementation not complete | Implement and validate M01–M15; contracts deliberately remain `specification_only`. |
| A6 | Foundation complete | Expand compile/lint/type/security gates to the complete supported source inventory; fix or formally quarantine legacy syntax failures. |
| A7 | Partial | Replace synchronous request execution with bounded jobs, add deployment security controls, and finish frontend/API integration tests. |
| A8 | Partial | Master, seasonal, ML and multi-proxy emit runtime audit JSON; instrument all adapters, comparisons, caches and API orchestration for one complete manifest per run. |
| A9 | Not complete | End-to-end reproducibility, independent scientific validation, uncertainty calibration, and deployment smoke tests. |

**Overall:** this branch delivers a substantial A1–A9 foundation and several high-priority fixes, but it does not honestly qualify as a completed A1–A9 programme or a release candidate. Do not mark the remaining phases complete until their closure conditions pass.
